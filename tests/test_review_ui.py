"""Window wiring for notes across cuts, native exports and the tour. Every backend is a mock."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import textwrap
import types
import unittest
from unittest import mock

from grin import cartridge, i18n, review, store
from grin.ui.theme import COLS
from tkhelp import new_tk

NEW_KEYS = ("c_history", "c_export", "c_tour", "history_title", "history_all", "history_empty", "history_none",
            "history_failed", "mark_done", "reopen", "show_done", "hide_done", "note_done", "note_open", "note_gone",
            "back", "export_title", "export_hint", "export_premiere", "export_resolve", "exported", "premiere_how",
            "resolve_how", "export_empty", "export_failed", "open_failed", "unavailable", "tour_failed")


def note(i, resolved=False, video="cut-1.mp4"):
    return dict(id=f"id{i}", text=f"Note {i}", t=float(5 * i), video=video, resolved=resolved)


def module(name, **attributes):
    m = types.ModuleType(name)
    m.__dict__.update(attributes)
    return m


class ReviewWindow(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        env = mock.patch.dict(os.environ, GRIN_HOME=str(self.dir / "home"))
        env.start()
        self.addCleanup(env.stop)
        store.configure(setup_done=True, language="en")
        from grin.ui import Window
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.withdraw()
        self.w = Window(root, live=False)

    def backends(self, **modules):
        patch = mock.patch.dict(sys.modules, {"grin." + k: v for k, v in modules.items()})
        patch.start()
        self.addCleanup(patch.stop)

    def texts(self):
        self.w.build()
        out = []
        for kind, data in self.w.rows:
            if kind == "buttons":
                out += [name for name, _, _ in data]
            elif kind == "line":
                out += [data[0], data[2]]
        return out

    def click(self, label):
        self.w.build()
        for kind, data in self.w.rows:
            if kind == "buttons":
                for name, action, _ in data:
                    if name == label:
                        return action()
            elif kind == "line" and label in (data[0], data[2]) and data[3]:
                return data[3]()
        self.fail(f"{label!r} not on screen: {self.texts()}")

    def test_new_sentences_in_both_languages(self):
        for key in NEW_KEYS:
            self.assertEqual(len(i18n.WORDS[key]), 2)
            self.assertTrue(all(s.strip() for s in i18n.WORDS[key]), key)
        self.assertFalse([k for k in NEW_KEYS if k.startswith(("pp_", "dr_"))])

    def test_commands_are_listed_and_old_prefixes_still_win(self):
        for lang in i18n.LANGUAGES:
            store.configure(language=lang)
            self.w.value.set("/")
            shown = self.texts()
            for name in ("history", "export", "tour"):
                self.assertIn("/" + name, shown)
                self.assertIn(i18n.t("c_" + name), shown)
        for typed, target in (("/e", "ask_eject"), ("/h", "show_history"), ("/ex", "show_export"),
                              ("/t", "tour"), ("/r", "choose_video")):
            with mock.patch.object(self.w, target) as called:
                self.w.value.set(typed)
                self.w.submit()
                called.assert_called_once_with()

    def test_resolve_and_reopen(self):
        set_resolved = mock.Mock(return_value=None)
        items = mock.Mock(side_effect=lambda include_resolved=False:
                          [note(1), note(2, video="cut-2.mp4")] + [note(3, True)] * include_resolved)
        self.backends(history=module("grin.history", items=items, set_resolved=set_resolved))
        for lang in i18n.LANGUAGES:
            store.configure(language=lang)
            self.w.command("history")
            self.assertEqual(self.w.mode, "history")
            items.assert_called_with(include_resolved=False)
            shown = self.texts()
            self.assertIn("0:05  Note 1", shown)
            self.assertIn("cut-2.mp4", shown)
            self.assertNotIn("0:15  Note 3", shown)
            self.click("0:05  Note 1")
            set_resolved.assert_called_with("id1", True)
            self.assertEqual(self.w.message, i18n.t("note_done"))
            self.click(i18n.t("show_done"))
            items.assert_called_with(include_resolved=True)
            self.assertIn(i18n.t("reopen"), self.texts())
            self.click("0:15  Note 3")
            set_resolved.assert_called_with("id3", False)
            self.assertEqual(self.w.message, i18n.t("note_open"))
            self.w.escape()
            self.assertIsNone(self.w.mode)

    def test_failures_are_translated_not_raw(self):
        set_resolved = mock.Mock(side_effect=ValueError("Unknown note C:/private/path"))
        self.backends(history=module("grin.history", items=lambda include_resolved=False: [note(1)],
                                     set_resolved=set_resolved))
        self.w.command("history")
        with self.assertLogs(level="ERROR"):
            self.click("0:05  Note 1")
        self.assertEqual(self.w.message, i18n.t("note_gone"))
        self.assertEqual(self.w.mode, "history")

        def broken(include_resolved=False):
            raise OSError("disk C:/private/path")
        self.w.escape()
        self.backends(history=module("grin.history", items=broken))
        with self.assertLogs(level="ERROR"):
            self.w.command("history")
        self.assertEqual(self.w.message, i18n.t("history_failed"))
        self.assertIsNone(self.w.mode)

    def test_bad_rows_are_skipped_and_pages_turn(self):
        rows = [note(i) for i in range(12)] + [{"id": 1}, "x", note(99) | {"t": float("nan")}]
        self.backends(history=module("grin.history", items=lambda include_resolved=False: rows))
        self.w.command("history")
        self.assertEqual(len(self.w.notes_list), 12)
        self.assertIn("1/3 >", self.texts())
        self.click("1/3 >")
        self.assertIn("2/3 >", self.texts())
        self.assertIn("0:25  Note 5", self.texts())
        self.assertLessEqual(len(self.w.rows), 18)

    def test_export_without_review(self):
        with mock.patch.object(review, "latest", return_value=None):
            self.w.command("export")
            self.click(i18n.t("export_premiere"))
        self.assertEqual(self.w.message, i18n.t("no_saved_review"))
        with mock.patch.object(review, "latest", return_value=dict(folder=str(self.dir), notes=[])):
            self.click(i18n.t("export_resolve"))
        self.assertEqual(self.w.message, i18n.t("export_empty"))

    def test_export_shows_path_and_instructions(self):
        notes = [dict(t=1.0, text="Lower music")]
        folder = self.dir / "review"
        for kind, name in (("premiere", "premiere"), ("resolve", "resolve_native")):
            out = folder / f"GRIN-{kind}.script"
            export = mock.Mock(return_value=out)
            self.backends(**{name: module("grin." + name, export=export)})
            for lang in i18n.LANGUAGES:
                store.configure(language=lang)
                with mock.patch.object(review, "latest", return_value=dict(folder=str(folder), notes=notes)):
                    self.w.command("export")
                    self.click(i18n.t("export_" + kind))
                export.assert_called_with(folder, notes)
                shown = " ".join(self.texts())
                self.assertIn(i18n.t("exported", i18n.t("export_" + kind)), shown)
                self.assertIn(out.name, self.texts())
                self.assertIn(str(folder), "".join(self.texts()))
                self.assertIn(textwrap.wrap(i18n.t(kind + "_how"), COLS - 7)[0], self.texts())
                with mock.patch.object(cartridge, "open_path") as opened:
                    self.click(i18n.t("open_folder"))
                    opened.assert_called_once_with(folder)
                self.click(i18n.t("back"))
                self.assertIsNone(self.w.mode)

    def test_export_errors_are_safe(self):
        latest = mock.patch.object(review, "latest", return_value=dict(folder=str(self.dir), notes=[note(1)]))
        latest.start()
        self.addCleanup(latest.stop)
        self.backends(resolve_native=None)
        self.w.command("export")
        self.click(i18n.t("export_resolve"))
        self.assertEqual(self.w.message, i18n.t("unavailable"))
        self.assertIsNone(self.w.exported)

        def boom(folder, notes):
            raise RuntimeError("secret C:/private/path")
        self.backends(premiere=module("grin.premiere", export=boom))
        with self.assertLogs(level="ERROR"):
            self.click(i18n.t("export_premiere"))
        self.assertEqual(self.w.message, i18n.t("export_failed"))
        self.assertIsNone(self.w.exported)

    def test_tour(self):
        words = mock.patch.dict(i18n.WORDS)
        words.start()
        self.addCleanup(words.stop)
        show = mock.Mock(side_effect=lambda parent: self.assertEqual(i18n.t("tour_x"), "Tour x"))
        self.backends(onboarding=module("grin.onboarding", show=show, STRINGS={"tour_x": ("Tour x", "Tour x")}))
        self.w.value.set("/tour")
        self.w.submit()
        show.assert_called_once_with(self.w.root)
        self.assertNotEqual(self.w.message, i18n.t("tour_failed"))
        self.backends(onboarding=None)
        self.w.command("tour")
        self.assertEqual(self.w.message, i18n.t("unavailable"))

    def test_review_tab_offers_the_new_screens(self):
        with mock.patch.object(review, "latest", return_value=dict(folder=str(self.dir), notes=[note(1)])):
            self.w.open("review")
            shown = self.texts()
        self.assertIn(i18n.t("history_title"), shown)
        self.assertIn(i18n.t("export_title"), shown)


class OnboardingSentences(unittest.TestCase):
    def setUp(self):
        for patch in (mock.patch.dict(i18n.WORDS), mock.patch.object(i18n, "_loaded", set())):
            patch.start()
            self.addCleanup(patch.stop)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = mock.patch.dict(os.environ, GRIN_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)
        store.configure(language="pt")

    def test_both_shapes(self):
        i18n.register({"ob_a": ("Hi", "Oi"), "back": ("X", "Y"), "ob_bad": ("only one",)})
        i18n.register({"en": {"ob_b": "Next", "ob_c": "Only English"}, "pt": {"ob_b": "Próximo"}})
        self.assertEqual(i18n.t("ob_a"), "Oi")
        self.assertEqual(i18n.t("ob_b"), "Próximo")
        self.assertEqual(i18n.t("ob_c"), "Only English")
        self.assertEqual(i18n.t("back"), "Voltar")
        self.assertNotIn("ob_bad", i18n.WORDS)

    def test_loaded_on_first_use(self):
        with mock.patch.dict(sys.modules, {"grin.onboarding": None}):
            with self.assertRaises(KeyError):
                i18n.t("ob_hello")
        fake = module("grin.onboarding", STRINGS={"en": {"ob_hello": "Hello"}, "pt": {"ob_hello": "Olá"}})
        with mock.patch.dict(sys.modules, {"grin.onboarding": fake}):
            self.assertEqual(i18n.t("ob_hello"), "Olá")


if __name__ == "__main__":
    unittest.main()
