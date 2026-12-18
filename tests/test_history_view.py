"""The history browser: stills, filters, full notes, undo. Temporary GRIN_HOME only, never a real one."""
import ast
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import types
import unittest
from unittest import mock

from grin import history, i18n, store
from grin.ui import history_view as hv
from tkhelp import new_tk

LONG = ("Lower the music under the interview. The second sentence is long on purpose, so the list shows a "
        "preview and the detail shows every word.\nSecond line stays too.")


def row(i, resolved=False, video="C:/cuts/cut-1.mp4", text=None):
    return dict(id=f"id{i}", text=text or f"Note {i}", t=float(i), video=video, resolved=resolved,
                folder="", created="", frame=None)


class PureParts(unittest.TestCase):
    def test_filters(self):
        notes = [row(1), row(2, True), row(3, video="D:/b/cut-2.mp4", text="Fix the COLOR")]
        self.assertEqual([n["id"] for n in hv.select(notes)], ["id1", "id3"])
        self.assertEqual([n["id"] for n in hv.select(notes, "done")], ["id2"])
        self.assertEqual(len(hv.select(notes, "all")), 3)
        self.assertEqual([n["id"] for n in hv.select(notes, "all", "color fix")], ["id3"])
        self.assertEqual([n["id"] for n in hv.select(notes, "all", "CUT-2")], ["id3"])
        self.assertEqual([n["id"] for n in hv.select(notes, "all", "", "C:/cuts/cut-1.mp4")], ["id1", "id2"])
        self.assertEqual(hv.select(notes, "open", "nothing like this"), [])

    def test_video_labels_and_text(self):
        notes = [row(1, video="C:/a/cut.mp4"), row(2, video="C:/b/cut.mp4"), row(3, video="C:/a/cut.mp4"),
                 row(4, video="C:/a/other.mp4")]
        self.assertEqual(hv.videos(notes), [("cut.mp4 (a)", "C:/a/cut.mp4"), ("cut.mp4 (b)", "C:/b/cut.mp4"),
                                            ("other.mp4", "C:/a/other.mp4")])
        self.assertEqual(hv.preview("a\n  b"), "a b")
        self.assertTrue(hv.preview("x" * 300).endswith("…"))
        self.assertLessEqual(len(hv.preview("x" * 300)), 160)
        self.assertEqual(hv.stamp("2026-12-18T10:22:03-03:00"), "2026-12-18 10:22")
        self.assertEqual(hv.stamp("yesterday"), "")

    def test_sentences_in_both_languages(self):
        keys = [k for k in i18n.WORDS if k.startswith("hv_")]
        self.assertGreater(len(keys), 30)
        for key in keys:
            en, pt = i18n.WORDS[key]
            self.assertTrue(en.strip() and pt.strip(), key)
            self.assertEqual(sorted(re.findall(r"\{\d\}", en)), sorted(re.findall(r"\{\d\}", pt)), key)
        source = Path(hv.__file__).read_text(encoding="utf-8")
        for call in ast.walk(ast.parse(source)):
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "t":
                key = call.args[0]
                if isinstance(key, ast.Constant):
                    self.assertIn(key.value, i18n.WORDS, key.value)

    def test_no_pillow_no_ffmpeg_means_no_still(self):
        with mock.patch.dict(sys.modules, {"PIL": None}), mock.patch.object(hv.safety, "find_program", return_value=None):
            self.assertIsNone(hv.decode("C:/nowhere/001.jpg", hv.THUMB))


class Home(unittest.TestCase):
    """Real reviews written in a temporary GRIN_HOME, standalone (no cartridge)."""

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name).resolve()
        env = mock.patch.dict(os.environ, GRIN_HOME=str(self.dir / "home"))
        env.start()
        self.addCleanup(env.stop)

    def review(self, name, video, notes):
        folder = store.folder("reviews") / name
        store.write(folder / "review.json", dict(video=video, created="2026-12-18T10:22:03-03:00", notes=notes))
        return folder

    def index(self, *folders):
        store.write(store.home() / "latest-review.json",
                    dict(folder=str(folders[0]), folders=[str(f) for f in folders]))


class Entries(Home):
    def test_frames_stay_inside_the_review(self):
        outside = self.dir / "outside.jpg"
        outside.write_bytes(b"x")
        folder = self.review("r1", "C:/cuts/cut.mp4", [
            dict(t=1, text="good", frame="frames/001.jpg"),
            dict(t=2, text="parent", frame="../outside.jpg"),
            dict(t=3, text="escape", frame="frames/../../../outside.jpg"),
            dict(t=4, text="absolute", frame=str(outside)),
            dict(t=5, text="missing", frame="frames/009.jpg"),
            dict(t=6, text="program", frame="frames/001.exe"),
            dict(t=7, text="folder", frame="frames/dir.jpg"),
            dict(t=8, text="none")])
        (folder / "frames").mkdir()
        (folder / "frames" / "001.jpg").write_bytes(b"jpeg")
        (folder / "frames" / "001.exe").write_bytes(b"x")
        (folder / "frames" / "dir.jpg").mkdir()
        self.index(folder)
        rows = {r["text"]: r for r in history.entries()}
        self.assertEqual(rows["good"]["frame"], str(folder / "frames" / "001.jpg"))
        for text in ("parent", "escape", "absolute", "missing", "program", "folder", "none"):
            self.assertIsNone(rows[text]["frame"], text)
        self.assertEqual(rows["good"]["folder"], str(folder))
        self.assertEqual(rows["good"]["created"], "2026-12-18T10:22:03-03:00")

    def test_items_unchanged_for_agents(self):
        folder = self.review("r1", "C:/cuts/cut.mp4", [dict(t=1, text="a", frame="frames/001.jpg")])
        self.index(folder)
        item, entry = history.items()[0], history.entries()[0]
        self.assertEqual(set(item), {"id", "text", "t", "video", "resolved"})
        self.assertEqual({k: entry[k] for k in item}, item)
        history.set_resolved(item["id"], True)
        self.assertEqual(history.items(), [])
        self.assertTrue(history.entries()[0]["resolved"])


class Browser(Home):
    def setUp(self):
        super().setUp()
        store.configure(setup_done=True, language="en")
        self.root = new_tk(self)
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        for p in (mock.patch.object(hv, "THREADED", False), mock.patch.object(hv.HistoryView, "raise_")):
            p.start()
            self.addCleanup(p.stop)
        from grin.ui import Window
        self.w = Window(self.root, live=False)
        r1 = self.review("r1", "C:/cuts/cut-1.mp4", [dict(t=2, text="Old cut note"), dict(t=9, text="Shared word")])
        r2 = self.review("r2", "C:/cuts/cut-2.mp4", [dict(t=1, text=LONG, frame="frames/001.png"),
                                                      dict(t=65, text="Shared word in cut two"),
                                                      dict(t=70, text="No still here")])
        (r2 / "frames").mkdir()
        import tkinter
        picture = tkinter.PhotoImage(master=self.root, width=8, height=6)
        picture.put("#91efb9", to=(0, 0, 8, 6))
        picture.write(str(r2 / "frames" / "001.png"), format="png")
        self.index(r2, r1)

    def open(self):
        self.w.command("history")
        self.click(i18n.t("hv_button"))
        view = self.w.browser
        view.top.withdraw()
        return view

    def click(self, label):
        self.w.build()
        for kind, data in self.w.rows:
            if kind == "buttons":
                for name, action, _ in data:
                    if name == label:
                        return action()
            elif kind == "line" and label in (data[0], data[2]) and data[3]:
                return data[3]()
        self.fail(f"{label!r} not on screen")

    def ids(self, view):
        return [n["text"] for n in view.shown]

    def test_quick_list_keeps_working_and_offers_the_browser(self):
        self.w.command("history")
        self.w.build()
        names = [name for kind, data in self.w.rows if kind == "buttons" for name, _, _ in data]
        self.assertIn(i18n.t("hv_button"), names)
        self.assertIn(i18n.t("show_done"), names)
        self.assertEqual(len(self.w.notes_list), 5)

    def test_one_window_with_stills_and_full_text(self):
        view = self.open()
        self.assertTrue(view.alive())
        self.assertEqual(self.ids(view)[0], LONG)
        self.assertEqual(view.count.get(), i18n.t("hv_count", 5, 5))
        card = view.cards[view.shown[0]["id"]]
        decoded = hv.decode(view.shown[0]["frame"], hv.THUMB) is not None
        if decoded:
            self.assertTrue(card["pic"].cget("image"))
        else:
            self.assertEqual(card["pic"].cget("text"), i18n.t("hv_no_still"))
        self.assertEqual(view.cards[view.shown[2]["id"]]["pic"].cget("text"), i18n.t("hv_no_still"))
        self.assertTrue(card["box"].bind("<Button-1>"))
        self.assertTrue(card["box"].bind("<Button-3>"))
        self.assertEqual(view.detail_text.get("1.0", "end-1c"), LONG)
        self.assertEqual(view.detail_text.cget("state"), "disabled")
        toplevels = [c for c in self.root.winfo_children() if c.winfo_class() == "Toplevel"]
        with mock.patch.object(hv, "HistoryView") as again:
            self.w.show_browser()
            again.assert_not_called()
        self.assertEqual(len([c for c in self.root.winfo_children() if c.winfo_class() == "Toplevel"]),
                         len(toplevels))
        view.raise_.assert_called()
        view.escape()
        self.assertFalse(view.alive())

    def test_filters(self):
        view = self.open()
        view.search.set("shared")
        self.assertEqual(len(view.shown), 5, "search waits for a pause in typing")
        view.apply()
        self.assertEqual(self.ids(view), ["Shared word in cut two", "Shared word"])
        view.video.set("C:/cuts/cut-1.mp4")
        view.apply()
        self.assertEqual(self.ids(view), ["Shared word"])
        view.search.set("no match at all")
        view.apply()
        self.assertEqual(view.shown, [])
        self.assertIsNone(view.note(view.selected))
        view.clear()
        self.assertEqual(len(view.shown), 5)
        history.set_resolved(view.shown[0]["id"], True)
        view.reload()
        view.status.set("done")
        view.apply()
        self.assertEqual(self.ids(view), [LONG])
        view.status.set("all")
        view.apply()
        self.assertEqual(len(view.shown), 5)

    def test_mark_done_undo_and_quick_list_follows(self):
        view = self.open()
        first = view.shown[0]
        view.choose(first["id"])
        view.toggle(first["id"])
        self.assertNotIn(first["id"], [n["id"] for n in history.items()])
        self.assertEqual(view.message.get(), i18n.t("hv_marked", hv.preview(first["text"], 60)))
        self.assertEqual(view.undo_button.winfo_manager(), "pack")
        self.assertEqual(len(self.w.notes_list), 4, "the quick list was reloaded")
        self.assertEqual(view.selected, view.shown[0]["id"])
        self.assertNotIn(first["id"], [n["id"] for n in view.shown])
        view.do_undo()
        self.assertIn(first["id"], [n["id"] for n in history.items()])
        self.assertEqual(view.message.get(), i18n.t("hv_undone"))
        self.assertEqual(view.undo_button.winfo_manager(), "")
        self.assertEqual(len(self.w.notes_list), 5)

    def test_bulk_asks_first_and_undoes_all(self):
        view = self.open()
        view.ask_bulk()
        self.assertEqual(view.message.get(), i18n.t("hv_confirm", 5))
        self.assertEqual(view.confirm_yes.winfo_manager(), "pack")
        view.toggle(view.shown[0]["id"])           # ignored while the question is open
        view.escape()                              # Esc answers no and keeps the window
        self.assertTrue(view.alive())
        self.assertEqual(len(history.items()), 5)
        self.assertEqual(view.confirm_yes.winfo_manager(), "")
        view.ask_bulk()
        view.confirm()
        self.assertEqual(history.items(), [])
        self.assertEqual(view.message.get(), i18n.t("hv_marked_many", 5))
        self.assertEqual(view.shown, [])
        view.do_undo()
        self.assertEqual(len(history.items()), 5)

    def test_failures_are_translated(self):
        view = self.open()
        broken = types.ModuleType("grin.history")
        broken.entries = history.entries
        broken.set_resolved = mock.Mock(side_effect=ValueError("Unknown note C:/private/path"))
        with mock.patch.dict(sys.modules, {"grin.history": broken}), self.assertLogs(level="ERROR"):
            view.toggle(view.shown[0]["id"])
        self.assertEqual(view.message.get(), i18n.t("note_gone"))
        self.assertEqual(view.undo_button.winfo_manager(), "")
        self.assertEqual(len(history.items()), 5)
        with mock.patch.dict(sys.modules, {"grin.history": None}):
            view.reload()
        self.assertEqual(view.message.get(), i18n.t("unavailable"))

    def test_quick_list_change_reaches_the_browser(self):
        view = self.open()
        self.w.command("history")
        self.click(f"0:01  {' '.join(LONG.split())}"[:200]) if False else self.w.toggle_note(self.w.notes_list[0])
        self.assertEqual(len(view.shown), 4)

    def test_mouse_and_keys(self):
        view = self.open()
        second = view.shown[1]["id"]
        view.hover(second, True)
        self.assertEqual(view.cards[second]["box"].cget("bg"), hv.HOVER)
        view.step(1)
        self.assertEqual(view.selected, second)
        self.assertEqual(view.cards[second]["box"].cget("bg"), hv.ACTIVE)
        typing = types.SimpleNamespace(widget=view.find, keysym="Down")
        self.assertIsNone(view.key(typing, lambda: self.fail("arrows belong to the search box")))
        with mock.patch("tkinter.Menu.tk_popup", autospec=True) as popup:
            view.context(types.SimpleNamespace(x_root=0, y_root=0), view.shown[0])
        menu = popup.call_args[0][0]
        self.assertEqual([menu.entrycget(i, "label") for i in range(3)],
                         [i18n.t("hv_mark_done"), i18n.t("hv_copy"), i18n.t("hv_open_folder")])
        self.assertEqual(view.selected, view.shown[0]["id"])
        view.copy(view.shown[0])
        self.assertEqual(view.top.clipboard_get(), LONG)
        self.assertEqual(view.message.get(), i18n.t("hv_copied"))

    def test_portuguese(self):
        store.configure(language="pt")
        view = self.open()
        self.assertEqual(view.top.title(), "GRIN  /  Histórico de revisões")
        self.assertEqual(view.count.get(), "5 de 5 notas")


if __name__ == "__main__":
    unittest.main()
