"""python -m unittest. Every test runs in its own temporary GRIN folder."""
import csv
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from tkhelp import new_tk
from unittest import mock
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from grin import asks, cartridge, cli, frog, i18n, markers, mcp, progress, resolve_setup, review, state, store, watch, windows
from grin.run import Reader, run


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        patch = mock.patch.dict(os.environ, GRIN_HOME=str(self.dir / "home"))
        patch.start()
        self.addCleanup(patch.stop)


class Progress(Base):
    def test_updates_keep_the_start_and_estimate_the_rest(self):
        with mock.patch("time.time", return_value=1000):
            progress.mark("a", "Film", 0)
        with mock.patch("time.time", return_value=1060):
            d = progress.mark("a", "Film", 50)
        self.assertEqual((d["started"], d["eta"]), (1000, 60))

    def test_bad_input_is_refused(self):
        for id in ("../x", "", "CON", "a/b", "x.", "a" * 81):
            with self.assertRaises(ValueError, msg=id):
                progress.mark(id, "x")
        for pct in (-1, 101, float("nan"), "5", True):
            with self.assertRaises(ValueError, msg=pct):
                progress.mark("a", "x", pct)

    def test_broken_files_never_reach_the_screen(self):
        f = store.folder("progress")
        for name, text in dict(a="{", b="[]", c='{"state":"running"}', d='{"state":"hack","started":1,"updated":1}').items():
            (f / f"{name}.json").write_text(text)
        progress.mark("good", "Good", 5)
        self.assertEqual([j["id"] for j in progress.items()], ["good"])

    def test_silent_jobs_are_marked_and_old_ones_leave(self):
        progress.mark("a", "A", 5)
        progress.mark("b", "B", 100, state="ok")
        later = progress.items(time.time() + 3600)
        self.assertEqual([(j["id"], j["stale"]) for j in later], [("a", True)])


class Run(Base):
    def test_reads_percentages(self):
        r = Reader(["ffmpeg", "-i", "a", "b"])
        r.read("  Duration: 00:01:40.00, start: 0")
        self.assertEqual(r.read("frame= 10 time=00:00:25.00 bitrate=1"), 25)
        self.assertEqual(Reader(["ffmpeg", "-i", "a", "-t", "50", "b"]).read("time=00:00:25.00"), 50)
        self.assertEqual(Reader(["blender", "-s", "1", "-e", "100"]).read("Fra:51 Mem:1M"), 50)
        self.assertEqual(Reader(["python"]).read("frame 30/120"), 25)
        self.assertEqual(Reader(["python"]).read("rendering 42.5% done"), 42.5)
        for line in ("2026/12/17", "450%", "nothing", "5/3"):
            self.assertIsNone(Reader(["python"]).read(line), line)

    def test_exit_code_and_result(self):
        with mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(run([sys.executable, "-c", "print('50%')"], "good", "good"), 0)
            self.assertEqual(run([sys.executable, "-c", "print('boom'); raise SystemExit(3)"], "bad", "bad"), 3)
        jobs = {j["id"]: j for j in progress.items()}
        self.assertEqual((jobs["good"]["state"], jobs["good"]["pct"]), ("ok", 100))
        self.assertEqual((jobs["bad"]["state"], jobs["bad"]["step"]), ("error", "exit code 3: boom"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_real_ffmpeg(self):
        out = self.dir / "a.mp4"
        with mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(run(["ffmpeg", "-f", "lavfi", "-i", "testsrc2=d=2:s=320x180", str(out)], id="f"), 0)
        self.assertEqual(progress.items()[0]["state"], "ok")


class Watch(Base):
    def test_an_export_grows_and_finishes(self):
        folder = self.dir / "exports"
        folder.mkdir()
        (folder / "old.mp4").write_bytes(b"x" * 10)
        store.configure(export_folders=[str(folder)])
        w = watch.Watcher()
        w.folders(0)
        film = folder / "film.mp4"
        film.write_bytes(b"x" * 10)
        w.folders(3)
        self.assertEqual(progress.items(), [])
        film.write_bytes(b"x" * 20)
        w.folders(6)
        self.assertEqual([(j["name"], j["state"], j["pct"]) for j in progress.items()], [("film.mp4", "running", None)])
        w.folders(10)
        self.assertEqual(progress.items()[0]["state"], "running")
        w.folders(6 + watch.QUIET)
        self.assertEqual(progress.items()[0]["state"], "ok")

    def test_a_removed_export_is_an_error(self):
        store.configure(export_folders=[str(self.dir)])
        w, film = watch.Watcher(), self.dir / "film.mov"
        film.write_bytes(b"1")
        w.folders(0)
        film.write_bytes(b"12")
        w.folders(3)
        film.unlink()
        w.folders(6)
        self.assertEqual(progress.items()[0]["state"], "error")


class Cartridge(Base):
    def project(self, name="Maré Alta"):
        root = self.dir / name
        (root / "edit").mkdir(parents=True)
        (root / "edit" / "Cut v04.prproj").write_bytes(b"x")
        return root

    def test_remembers_where_you_stopped(self):
        root = self.project()
        file = cartridge.create(root)
        self.assertEqual(file.name, "Maré Alta.grin")
        cartridge.insert(file)
        cartridge.note("stopped", "scene 12, the beach")
        cartridge.note("decision", "no music at the start")
        cartridge.eject()
        self.assertIsNone(cartridge.active())
        cartridge.insert(cartridge.create(root))
        d = cartridge.active()[1]
        self.assertEqual((d["stopped"], d["decisions"][0]["text"]), ("scene 12, the beach", "no music at the start"))
        self.assertEqual(cartridge.current_project(d).name, "Cut v04.prproj")
        self.assertEqual(len(list(cartridge.every())), 1)
        self.assertEqual(sorted(p.name for p in root.iterdir()), ["edit"])

    def test_refuses_dangerous_cartridges(self):
        good = store.read(cartridge.create(self.project()))
        for change in (dict(folder="\\\\server\\share"), dict(folder="relative"), dict(projects=[str(self.dir / "x.exe")]),
                       dict(projects=[str(self.dir / "other" / "x.prproj")]), dict(name=""), dict(decisions=[1]), dict(grin=2)):
            with self.assertRaises(ValueError, msg=change):
                cartridge.validate(good | change)
        program = self.dir / "a.exe"
        program.write_bytes(b"x")
        with self.assertRaises(ValueError):
            cartridge.open_path(program)


class Markers(Base):
    def test_exact_rates(self):
        self.assertEqual(markers.frame(1001, 23.976), 24000)
        self.assertEqual(markers.frame(3600, 25), 90000)
        self.assertEqual(markers.timecode(90061, 25), "01:00:02:11")
        self.assertEqual(markers.start_frames("01:00:00:00", 23.976), 86400)
        for bad in ("1:2", "00:00:00:24", "00:61:00:00"):
            with self.assertRaises(ValueError, msg=bad):
                markers.start_frames(bad, 24)

    def test_only_edl_wraps_at_midnight(self):
        notes = [dict(t=86401, text="day two", by="typed")]
        markers.export(self.dir, dict(video=str(self.dir / "a.mp4"), video_name="a.mp4", fps=24, start="00:00:00:00",
                                      width=1920, height=1080, duration=86402, notes=notes))
        with (self.dir / "markers.csv").open(encoding="utf8") as f:
            self.assertEqual(next(csv.DictReader(f))["timecode"], "24:00:01:00")
        self.assertIn("00:00:01:00 00:00:01:01", (self.dir / "markers-resolve.edl").read_text())
        self.assertIn("23:59:59:23 00:00:00:00", markers.edl([dict(t=0, text="end")], 24, "23:59:59:23"))

    def test_every_format(self):
        notes = [dict(t=2.0, text="=SUM(1) | depois", by="typed"), dict(t=1.5, text="céu <claro> & frio", by="voice")]
        out = self.dir / "r"
        markers.export(out, dict(video=str(self.dir / "a b&c.mp4"), video_name="a b&c.mp4", fps=24.0, start="01:00:00:00",
                                 width=1920, height=1080, duration=10.0, notes=notes))
        seq = ET.parse(out / "markers-premiere.xml").getroot().find("sequence")
        self.assertEqual([(m.find("in").text, m.find("comment").text) for m in seq.findall("marker")],
                         [("36", "céu <claro> & frio"), ("48", "=SUM(1) | depois")])
        self.assertTrue(seq.find(".//pathurl").text.startswith("file:///"))
        self.assertEqual([p.text for p in seq.findall(".//pixelaspectratio")], ["square", "square"])
        edl = (out / "markers-resolve.edl").read_text("utf-8")
        self.assertIn("01:00:01:12 01:00:01:13", edl)
        self.assertIn("|M:=SUM(1) / depois |D:1", edl)
        rows = list(csv.DictReader(io.StringIO((out / "markers.csv").read_text("utf-8"))))
        self.assertEqual(rows[1]["note"], "'=SUM(1) | depois")
        self.assertEqual((store.home() / "latest-markers.tsv").read_text("utf-8").splitlines()[0], "1.5000\tcéu <claro> & frio")


class Review(Base):
    def setUp(self):
        super().setUp()
        self.video = self.dir / "cut.mp4"
        self.video.write_bytes(bytes(range(256)) * 4)
        for name, value in dict(probe={}, has_whisper=False).items():
            p = mock.patch.object(review, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)
        self.server = review.serve(self.video, open_browser=False)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, path, body=None, key=None, **headers):
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data=body)
        request.add_header("X-Grin-Key", self.server.key if key is None else key)
        for k, v in headers.items():
            request.add_header(k.replace("_", "-"), v)
        try:
            with urllib.request.urlopen(request, timeout=5) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    def test_time_follows_pauses_seeks_and_speed(self):
        track = [[0, 10, 1], [2000, 12, 0], [5000, 60, 1], [6000, 61, 2]]
        for at, expected in ((1000, 11), (4000, 12), (5500, 60.5), (7000, 63), (2000, 12)):
            self.assertEqual(review.video_time(track, at), expected)
        self.assertEqual(review.video_time([], 5), 0)

    def test_pauses_split_the_notes(self):
        words = [mock.Mock(start=a, end=b, word=w) for a, b, w in (
            (1, 1.2, " Too"), (1.3, 1.5, " long."), (1.6, 1.9, " Really."), (2.4, 2.6, " Warmer"), (4, 4.2, " sky"))]
        self.assertEqual(list(review.sentences(words)), [(1, "Too long. Really."), (2.4, "Warmer"), (4, "sky")])
        self.assertEqual(list(review.sentences([])), [])

    def test_only_the_page_grin_opened_gets_in(self):
        self.assertEqual(self.call("/status", key="wrong")[0], 403)
        self.assertEqual(self.call("/status", Origin="https://evil.example")[0], 403)
        self.assertEqual(self.call("/status", Host="evil.example")[0], 403)
        self.assertEqual(self.call("/start", b"{}", Origin="https://evil.example")[0], 403)
        self.assertEqual(self.call("/../store.py")[0], 404)
        self.assertEqual(self.call("/status")[0], 200)

    def test_video_ranges(self):
        self.assertEqual(self.call("/video", Range="bytes=2-4"), (206, b"\x02\x03\x04"))
        self.assertEqual(self.call("/video", Range="bytes=-2"), (206, b"\xfe\xff"))
        self.assertEqual(self.call("/video", Range="bytes=9999-")[0], 416)
        self.assertEqual(len(self.call("/video")[1]), 1024)

    def test_a_whole_review(self):
        post = lambda path, d: self.call(path, d if isinstance(d, bytes) else json.dumps(d).encode())
        self.assertEqual(post("/start", {})[0], 200)
        self.assertEqual(post("/start", {})[0], 400)
        self.assertEqual(post("/audio", b"voice")[0], 200)
        code, body = post("/stop", dict(track=[[0, 0, 1]], typed=[dict(t=1.5, text=" warmer ")], fps=25, duration=8))
        self.assertEqual((code, json.loads(body)["state"], json.loads(body)["error"]), (200, "edit", "no-whisper"))
        self.assertEqual(post("/save", dict(notes=[], fps=25, start="nope"))[0], 400)
        code, body = post("/save", dict(notes=json.loads(body)["notes"], fps=25, start="00:00:00:00"))
        self.assertEqual(json.loads(body)["state"], "saved")
        last = review.latest()
        self.assertEqual((last["notes"][0]["text"], last["notes"][0]["timecode"]), ("warmer", "00:00:01:13"))
        self.assertIn("1 notes on", state.text())

    def test_review_cli_waits_without_reading_stdin(self):
        with mock.patch.object(review, "serve") as serve, mock.patch("builtins.input") as read, \
                mock.patch("time.sleep", side_effect=KeyboardInterrupt), mock.patch("sys.stdout", io.StringIO()):
            read.side_effect = AssertionError("stdin may be a blocked pipe")
            cli.main(["review", str(self.video)])
        serve.return_value.shutdown.assert_called_once()
        serve.return_value.server_close.assert_called_once()

    def test_voice_lands_on_the_video_time(self):
        with mock.patch.object(review, "has_whisper", return_value=True), \
                mock.patch.object(review, "transcribe", return_value=iter([(3.0, "cut here")])):
            self.assertEqual(self.call("/start", b"")[0], 200)
            self.assertEqual(self.call("/audio", b"x")[0], 200)
            body = json.dumps(dict(track=[[0, 20, 0], [1000, 20, 1]], typed=[])).encode()
            self.assertEqual(self.call("/stop", body)[0], 200)
            for _ in range(100):
                status = json.loads(self.call("/status")[1])
                if status["state"] == "edit":
                    break
                time.sleep(0.02)
        self.assertEqual(status["state"], "edit")
        self.assertEqual(status["notes"], [dict(t=22.0, text="cut here", by="voice")])


class Agents(Base):
    def rpc(self, method, **params):
        return mcp.handle(dict(jsonrpc="2.0", id=1, method=method, params=params))

    def test_mcp(self):
        self.assertEqual(self.rpc("initialize", protocolVersion="2025-06-18")["result"]["protocolVersion"], "2025-06-18")
        self.assertIsNone(mcp.handle(dict(jsonrpc="2.0", method="notifications/initialized")))
        self.assertEqual(self.rpc("nope")["error"]["code"], -32601)
        tools = {x["name"] for x in self.rpc("tools/list")["result"]["tools"]}
        use = lambda tool, **a: self.rpc("tools/call", name=tool, arguments=a)["result"]
        self.assertFalse(use("grin_progress", id="x", name="Captions", pct=40).get("isError"))
        self.assertIn("running: Captions 40%", use("grin_state")["content"][0]["text"])
        self.assertTrue(use("grin_progress", id="../x", name="x")["isError"])
        self.assertTrue(use("grin_progress")["isError"])
        self.assertTrue(use("nope")["isError"])
        id = use("grin_ask", question="Blue or green?", options=["blue", "green"])["content"][0]["text"].split()[-1]
        asks.answer(id, "green")
        self.assertEqual(use("grin_answer", id=id)["content"][0]["text"], "Answer: green")
        self.assertEqual(tools, {"grin_state", "grin_notes", "grin_progress", "grin_ask", "grin_answer"})

    def test_mcp_over_stdio(self):
        lines = [dict(jsonrpc="2.0", id=1, method="initialize", params={}), dict(jsonrpc="2.0", method="notifications/initialized"),
                 dict(jsonrpc="2.0", id=2, method="tools/call", params=dict(name="grin_progress", arguments=dict(id="é", name="Ação")))]
        out = subprocess.run([sys.executable, "-m", "grin", "mcp"], input="\n".join(map(json.dumps, lines)) + "\n{bad\n",
                             capture_output=True, encoding="utf-8", timeout=30, cwd=Path(__file__).parents[1]).stdout.splitlines()
        self.assertEqual(len(out), 3)
        self.assertIn("Ação", out[1])
        self.assertEqual(json.loads(out[2])["error"]["code"], -32700)

    def test_questions(self):
        id = asks.ask("Ready?")
        with self.assertRaises(ValueError):
            asks.answer(id, "maybe")
        with self.assertRaises(ValueError):
            asks.get("../x")
        self.assertEqual(len(asks.pending()), 1)
        asks.answer(id, "yes")
        self.assertEqual((asks.pending(), asks.wait(id, 0)), ([], "yes"))

    def test_command_line(self):
        self.assertEqual(cli.main(["mark", "a", "Film", "30"]), 0)
        self.assertEqual(cli.main(["set", "focus", "on"]), 0)
        self.assertTrue(store.config()["focus"])
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(cli.main(["set", "nope", "1"]), 1)
            self.assertEqual(cli.main(["notes"]), 1)


class Small(Base):
    def test_frog_never_flashes(self):
        for act in frog.ACTS:
            self.assertLessEqual(6 + sum(f[1] for f in act), frog.EVERY)
            self.assertTrue(all(f[1] >= 0.8 for f in act))
        self.assertEqual(frog.idle(0), frog.lines("sleep"))

    def test_both_languages_are_complete(self):
        for table in (i18n.WORDS, i18n.WEB):
            for key, value in table.items():
                self.assertEqual(len(value), 2, key)
                self.assertEqual(value[0].count("{"), value[1].count("{"), key)

    def test_hotkeys(self):
        self.assertEqual(windows.parse_hotkey("Ctrl + Alt + G"), (3, ord("G")))
        for bad in ("g", "ctrl+", "ctrl+f12", "hyper+g"):
            with self.assertRaises(ValueError, msg=bad):
                windows.parse_hotkey(bad)

    def test_resolve_install(self):
        with self.assertRaises(ValueError):
            resolve_setup.install(self.dir / "missing")
        paths = resolve_setup.install(self.dir)
        names = {p.name for p in paths}
        for path in paths:
            script = path.read_text("utf-8")
            self.assertNotIn("@resolve_", script)
            self.assertIn("markers-resolve.edl" if "Import" in path.name else "/watch", script)
        self.assertEqual(names, {"GRIN Watch Renders.lua", "GRIN Import Markers.lua"})


def screen():
    if sys.platform == "win32":
        return True
    return sys.platform.startswith("linux") and bool(os.environ.get("DISPLAY"))


@unittest.skipUnless(screen(), "needs a screen")
class Screen(Base):
    def test_every_view_draws_in_both_languages(self):
        from grin.ui import COMMANDS, Window
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.withdraw()
        (self.dir / "Film").mkdir()
        (self.dir / "Film" / "a.prproj").write_bytes(b"x")
        w = Window(root, live=False)
        self.assertEqual(w.mode, "setup")
        w.end_setup()
        progress.mark("a", "A very long name for a render that does not fit on the line", 40)
        progress.mark("b", "Broken", state="error", step="disk full")
        w.load(str(self.dir / "Film"))
        for language in i18n.LANGUAGES:
            store.configure(language=language)
            for tab in (None, "now", "project", "review"):
                w.tab = tab
                w.refresh()
                self.assertTrue(w.c.find_all())
            w.value.set("/")
            self.assertGreaterEqual(len(w.rows), len(COMMANDS))
            w.value.set("")
        asks.ask("Export now?", ["yes", "later"])
        w.tab = None
        w.refresh()
        key = next(k for k in w.hot if isinstance(k, tuple) and k[1] == "later")
        w.hot[key][4]()
        self.assertEqual(asks.pending(), [])
        w.value.set("/decided no music")
        w.submit()
        self.assertEqual(cartridge.active()[1]["decisions"][0]["text"], "no music")
        w.ask_eject()
        w.value.set("scene 3")
        w.submit()
        self.assertIsNone(cartridge.active())
        self.assertEqual(next(cartridge.every())[1]["stopped"], "scene 3")


if __name__ == "__main__":
    unittest.main()
