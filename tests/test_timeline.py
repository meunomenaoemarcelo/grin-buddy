"""The Timeline without a browser: files, versions, comments, cuts, the server and the commands.
The videos are made by ffmpeg inside a temporary folder. Without ffmpeg, only those tests are skipped."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request

from grin import cli, i18n, review, safety, store
from grin.timeline import add, cuts, library, server

FFMPEG = safety.find_program("ffmpeg") and safety.find_program("ffprobe")


def quiet(*_):
    pass


def make_video(file, colors, sound=True):
    """One solid color per block."""
    args = [x for color, seconds in colors for x in ("-f", "lavfi", "-i", f"color={color}:s=320x240:r=24:d={seconds}")]
    length = sum(s for _, s in colors)
    tone = ["-f", "lavfi", "-i", f"sine=440:d={length}", "-map", f"{len(colors)}:a", "-c:a", "aac"] if sound else []
    subprocess.run([safety.find_program("ffmpeg"), "-y", "-v", "error", *args, *tone[:4], "-filter_complex",
                    f"concat=n={len(colors)}:v=1[v]", "-map", "[v]", *tone[4:], "-pix_fmt", "yuv420p",
                    "-c:v", "libx264", str(file)], check=True)


def blocks(*pairs):
    return [dict(start=s, title=t) for s, t in pairs]


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        env = mock.patch.dict(os.environ, GRIN_HOME=str(self.dir / "home"))
        env.start()
        self.addCleanup(env.stop)
        store.configure(language="en")

    def fake(self, version="aaaa", **more):
        """A video folder without a real video."""
        folder = library.home() / "x"
        folder.mkdir(exist_ok=True)
        tl = dict(title="X", file=str(self.dir / f"{version}.mp4"), proxy=None, version=version, created="2026-01-01 10:00:00",
                  duration=12.0, fps="24/1", blocks=add.tidy(blocks((0, "One"), (4, "Two"), (8, "Three")), 12.0)) | more
        library.install(folder, tl)
        return folder

    def say(self, folder, **data):
        with mock.patch.object(library, "keep_frames"):
            return library.comment(folder, dict(dict(t=5, text="Greener", version="aaaa"), **data))

    def notes(self, folder):
        return (folder / "NOTES.md").read_text("utf-8")


class Comments(Base):
    def test_life_of_a_comment(self):
        d = self.fake()
        c = self.say(d)
        self.assertEqual((c["block"], c["state"], c["t"]), ("Two", "open", 5.0))
        self.assertIn(f"- **0:05.00, frame 120** («Two») Greener `{c['id']}`", self.notes(d))
        library.answer(d, c["id"], "Made it greener")
        self.assertIn("Made it greener", self.notes(d))
        shown = library.with_answers(d, library.comments(d), library.timeline(d))[0]
        self.assertEqual(shown["answer"]["text"], "Made it greener")
        self.assertEqual(shown["state"], "open", "an answer never closes a comment")
        again = library.comment(d, dict(id=c["id"], version="aaaa", not_yet=True))
        self.assertNotIn("answer", again)
        self.assertEqual(again["history"][0]["answer"], "Made it greener")
        self.assertIn("Not solved yet", self.notes(d))
        library.answer(d, c["id"], "Second try")
        changed = self.say(d, id=c["id"], text="Actually, bluer")
        self.assertNotIn("answer", changed, "an answer to the old text does not answer the new one")
        self.assertEqual(library.comment(d, dict(id=c["id"], version="aaaa", state="resolved"))["state"], "resolved")

    def test_the_same_send_twice_is_one_comment(self):
        d = self.fake()
        self.assertEqual(self.say(d, key="k1")["id"], self.say(d, key="k1")["id"])
        self.assertEqual(len(library.comments(d)), 1)

    def test_refuses_what_makes_no_sense(self):
        d = self.fake()
        for bad in (dict(text=" "), dict(text="x" * 5001), dict(t=-1), dict(t=99), dict(t=float("nan")), dict(t_end=4),
                    dict(state="gone"), dict(id="nope"), dict(version="old")):
            with self.assertRaises(ValueError, msg=bad):
                self.say(d, **bad)
        self.assertEqual(library.comments(d), [])

    def test_a_damaged_file_is_never_overwritten(self):
        d = self.fake()
        (d / "comments.json").write_text("[{", "utf-8")
        with self.assertRaises(ValueError):
            self.say(d)
        self.assertEqual((d / "comments.json").read_text("utf-8"), "[{")

    def test_many_writers_lose_nothing(self):
        d = self.fake()
        with mock.patch.object(library, "keep_frames"):
            threads = [threading.Thread(target=library.comment, args=(d, dict(t=1, text=f"n{i}", version="aaaa")))
                       for i in range(12)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual({c["text"] for c in library.comments(d)}, {f"n{i}" for i in range(12)})


class Versions(Base):
    def files(self, d):
        return {n: (d / n).read_bytes() for n in ("timeline.json", "comments.json")}

    def test_accept_reject_and_undo(self):
        d = self.fake()
        c = self.say(d)
        before = self.files(d)
        self.fake("bbbb")
        self.assertTrue(library.answer(d, c["id"], "Painted"))
        self.assertEqual(self.files(d), before, "a new version does not touch the current one")
        self.assertIn("waiting for the person's decision", self.notes(d))

        def decide(action, current="aaaa"):
            last = library.undoable(d, library.timeline(d))
            return library.decide(d, dict(action=action, version="bbbb", current=current, decision=last and last["id"]))
        with self.assertRaises(library.Conflict):
            decide("accept", "old")
        with self.assertRaises(ValueError):
            decide("nothing")
        with self.assertRaises(ValueError):
            self.say(d, id=c["id"], state="resolved", version="bbbb")
        decide("reject")
        self.assertEqual(self.files(d), before)
        self.assertIn("Rejected on", self.notes(d))
        decide("revert")
        decide("accept")
        self.assertEqual(library.timeline(d)["version"], "bbbb")
        self.assertEqual(library.with_answers(d, library.comments(d), library.timeline(d))[0]["answer"]["text"], "Painted")
        with self.assertRaises(ValueError):
            decide("revert", "bbbb")    # the earlier file is gone
        (self.dir / "aaaa.mp4").touch()
        decide("revert", "bbbb")
        self.assertEqual(self.files(d), before)

    def test_a_version_nobody_decided_on_is_recorded(self):
        d = self.fake()
        self.fake("bbbb")
        self.fake("cccc")
        self.assertEqual(library.load(d / "decisions.json")[-1]["action"], "replaced")
        self.assertIsNone(library.undoable(d, library.timeline(d)))
        self.assertEqual(library.candidate(d, library.timeline(d))["version"], "cccc")


class Cuts(Base):
    def body(self, d, **clip):
        cut = json.loads(json.dumps(cuts.load(d, library.timeline(d))))
        cut["clips"][0].update(clip)
        return dict(version="aaaa", rev=cut["rev"], tracks=cut["tracks"], clips=cut["clips"])

    def test_the_untouched_cut(self):
        cut = cuts.untouched(library.timeline(self.fake()))
        self.assertEqual([(c["track"], c["start"], c["dur"]) for c in cut["clips"]][:3], [("V1", 0, 96), ("A1", 0, 96), ("V1", 96, 96)])

    def test_refuses_what_makes_no_sense(self):
        d = self.fake()
        for bad in (dict(start=5), dict(dur=0), dict(dur=10 ** 6), dict(source=-1), dict(speed=50), dict(speed=float("nan")),
                    dict(start=1.5), dict(track="V9"), dict(kind="x"), dict(id="../a"), dict(id="a0"), dict(db=99), dict(start=True)):
            data = self.body(d, **bad)
            if bad == dict(id="a0"):
                data["clips"][0]["id"] = data["clips"][1]["id"]
            with self.assertRaises(ValueError, msg=bad):
                cuts.save(d, data)
        with self.assertRaises(library.Conflict):
            cuts.save(d, dict(self.body(d), rev=7))
        self.assertFalse((d / "cuts").exists())

    def test_saved_cut_reaches_the_agents(self):
        d = self.fake()
        cuts.save(d, self.body(d))
        self.assertNotIn("The person's cut", self.notes(d), "saving without changes is not a cut")
        data = self.body(d)
        data["clips"] = [c for c in data["clips"] if c["group"] != "g1"]
        for c in data["clips"]:
            if c["group"] == "g2":
                c.update(start=96, speed=2, dur=48)
        data["clips"][0].update(note="hold\n- **V1** fake", dissolve=0)
        data["clips"].append(dict(data["clips"][0], id="t1", track="V2", kind="text", group="", note="Rio, 1998"))
        self.assertEqual(cuts.save(d, data), dict(rev=2))
        text = self.notes(d)
        for line in ("**V1+A1** place 0:04.00–0:06.00 (frames 96–144) · source 0:08.00–0:12.00 (frames 192–288) · «Three» · speed 200%",
                     "TEXT ON SCREEN «Rio, 1998»", "note «hold - **V1** fake»",
                     "Picture of the finished video left out: 0:04.00–0:08.00 (frames 96–192)", "New length: 0:06.00 (was 0:12.00)"):
            self.assertIn(line, text)


class Safety(Base):
    def test_two_windows_do_not_replace_each_other(self):
        d = self.fake()
        c = self.say(d)
        self.say(d, id=c["id"], text="Window one", revision=c["revision"])
        with self.assertRaises(library.Conflict):
            self.say(d, id=c["id"], text="Window two", revision=c["revision"])
        self.assertEqual(library.comments(d)[0]["text"], "Window one")

    def test_a_removed_comment_does_not_come_back(self):
        d = self.fake()
        c = self.say(d, key="k")
        self.say(d, id=c["id"], state="deleted", was="open")
        with self.assertRaises(library.Conflict):
            self.say(d, id=c["id"], state="resolved", was="open")
        with self.assertRaises(library.Conflict):
            self.say(d, key="k")
        self.say(d, id=c["id"], state="open", was="deleted")    # undo
        self.say(d, id=c["id"], text="Edited")
        with self.assertRaises(library.Conflict):
            self.say(d, key="k")
        self.assertEqual([c["text"] for c in library.comments(d)], ["Edited"])

    def test_a_repeated_request_is_one_comment(self):
        d = self.fake()
        self.say(d, key="k", text="One")
        self.say(d, key="k", text="One")
        self.say(d, key="k", text="Two")
        self.say(d, key="k", text="Three")
        self.assertEqual([c["text"] for c in library.comments(d)], ["Three"])

    def test_the_frame_in_the_notes_is_the_one_on_screen(self):
        d = self.fake()
        self.say(d, t=0.04375, t_end=0.0521)
        self.assertIn(", frame 1**", self.notes(d))
        self.assertEqual(library.comments(d)[0]["t_end"], 0.0521)

    def test_no_path_comes_from_the_json(self):
        d = self.fake()
        tl = library.timeline(d)
        for bad in ("../../outside", "a/b", "a\\b", "..", "", None):
            with self.assertRaises(ValueError):
                cuts.cut_file(d, dict(tl, version=bad))
            store.write(d / "timeline.json", dict(tl, version=bad))
            with self.assertRaises(ValueError):
                library.timeline(d)
        store.write(d / "timeline.json", tl)
        store.write(d / "comments.json", [dict(id="../x", t=1, text="a", state="open", version="aaaa")])
        with self.assertRaises(ValueError):
            library.comments(d)

    def test_an_answer_to_the_old_text_is_not_shown_as_done(self):
        d = self.fake()
        c = self.say(d)
        self.fake("bbbb")
        library.answer(d, c["id"], "Painted")
        library.refresh(d, library.timeline(d), library.comments(d))
        self.assertIn("«Painted»", self.notes(d))
        self.say(d, id=c["id"], text="Something else", revision=c["revision"])
        self.assertNotIn("«Painted»", self.notes(d))


class Blocks(Base):
    def test_from_speech(self):
        spoken = [(0.5, 3, "Today we talk about film and"), (3.2, 6, "how it is kept."), (20, 24, "The vault"), (40, 41, "Bye.")]
        out = add.tidy(add.blocks_from_speech(spoken, 60), 60)
        self.assertEqual(out[0]["title"], "Today we talk about film")
        self.assertEqual([b["title"] for b in out][-1], "Ending")
        self.assertEqual(out[0]["start"], 0)
        self.assertTrue(all(a["end"] == b["start"] for a, b in zip(out, out[1:], strict=False)))
        self.assertEqual(out[-1]["end"], 60)

    def test_repeated_titles_are_told_apart(self):
        self.assertEqual([b["title"] for b in add.tidy(blocks((0, "A"), (5, "A"), (5.1, "B")), 20)], ["A", "A (2)"])

    def test_both_languages_have_the_same_gaps(self):
        for key, (en, pt) in i18n.TIMELINE.items():
            self.assertEqual({c for c in "01" if "{%s}" % c in en}, {c for c in "01" if "{%s}" % c in pt}, key)


@unittest.skipUnless(FFMPEG, "needs ffmpeg")
class Videos(Base):
    def setUp(self):
        super().setUp()
        voice = mock.patch.object(review, "has_whisper", return_value=False)
        voice.start()
        self.addCleanup(voice.stop)

    def test_add_then_a_new_version(self):
        one, two = self.dir / "one.mp4", self.dir / "two.mov"
        make_video(one, [("yellow", 10), ("cyan", 10)])
        make_video(two, [("yellow", 9), ("lime", 5)], sound=False)
        sums = [hashlib.sha256(f.read_bytes()).digest() for f in (one, two)]
        name, message = add.add(one, "Café: final_1", quiet)
        self.assertEqual((name, message), ("cafe-final-1", i18n.tl("a_no_voice")))
        d = library.find(name)
        tl = library.timeline(d)
        self.assertEqual([(b["title"], b["start"]) for b in tl["blocks"]], [("Scene 1", 0), ("Scene 2", 10.0)])
        self.assertIsNone(tl["proxy"], "an ordinary mp4 plays as it is")
        self.assertEqual(add.add(one, "Again", quiet), (name, i18n.tl("a_there")))
        with self.assertRaises(ValueError):
            add.new_version(d, one, quiet)
        add.new_version(d, two, quiet, blocks((0, "Scene 1"), (9, "Green")))
        new = library.candidate(d, tl)
        self.assertTrue(Path(new["proxy"]).is_file(), "a .mov gets a light copy")
        self.assertEqual(sums, [hashlib.sha256(f.read_bytes()).digest() for f in (one, two)], "the videos were only read")
        two.write_bytes(one.read_bytes() + b"0")
        library.decide(d, dict(action="accept", version=new["version"], current=tl["version"]))
        with self.assertRaisesRegex(ValueError, "another name"):
            add.new_version(d, two, quiet)

    def test_cancel_leaves_nothing_behind(self):
        file = self.dir / "a.mp4"
        make_video(file, [("yellow", 3)])
        job = add.Job("a.mp4")

        def stop(*_):
            job.stop.set()
            return job.step("listening")
        with mock.patch.object(add, "blocks_of", stop):
            job.run(file, "A")
        self.assertEqual(job.info["state"], "canceled")
        self.assertEqual(library.every(), [])
        self.assertEqual(list(library.home().iterdir()), [])

    def test_cancel_keeps_what_it_did_not_create(self):
        file = self.dir / "a.mov"
        make_video(file, [("yellow", 3)])

        def stop(*_):
            (library.home() / "a" / "mine.txt").write_text("keep")
            raise OSError
        with mock.patch.object(add, "blocks_of", stop), self.assertRaises(OSError):
            add.add(file, "A", quiet)
        self.assertEqual([f.name for f in (library.home() / "a").iterdir()], ["mine.txt"])

    def test_cancel_while_waiting_for_another_window(self):
        file = self.dir / "a.mp4"
        make_video(file, [("yellow", 3)])
        job, real = add.Job("a"), add.prepare

        def then_cancel(*args):
            done = real(*args)
            job.stop.set()
            return done
        with mock.patch.object(add, "prepare", then_cancel):
            job.run(file, "A")
        self.assertEqual(job.info["state"], "canceled")
        self.assertEqual(library.every(), [])

    def test_the_same_version_twice_does_not_touch_the_copy(self):
        one, two = self.dir / "one.mp4", self.dir / "two.mov"
        make_video(one, [("yellow", 3)])
        make_video(two, [("lime", 3)])
        d = library.find(add.add(one, "A", quiet)[0])
        add.new_version(d, two, quiet)
        proxy = Path(library.candidate(d, library.timeline(d))["proxy"])
        before = proxy.read_bytes()
        with mock.patch.object(add, "light_copy", side_effect=AssertionError("written again")):
            add.new_version(d, two, quiet)
        self.assertEqual(proxy.read_bytes(), before)
        for size in (3, len(before) // 3):    # a damaged copy is made again
            proxy.write_bytes(before[:size])
            add.new_version(d, two, quiet)
            self.assertTrue(add.whole(proxy, 3))
        self.assertFalse(add.whole(proxy, 8))
        self.assertEqual(list(d.glob("making-*")), [])

    def test_the_same_video_from_two_windows_is_added_once(self):
        file, ready, out = self.dir / "a.mp4", threading.Barrier(2), []
        make_video(file, [("yellow", 3)])
        real = add.prepare

        def together(*args):
            ready.wait(20)
            return real(*args)
        with mock.patch.object(add, "prepare", together):
            both = [threading.Thread(target=lambda: out.append(add.add(file, "A", quiet)[0])) for _ in range(2)]
            [t.start() for t in both]
            [t.join(60) for t in both]
        self.assertEqual(len(library.every()), 1)
        self.assertEqual(out, [library.every()[0].name] * 2)

    def test_not_a_video(self):
        (self.dir / "a.mp4").write_text("hello")
        job = add.Job("a.mp4")
        job.run(self.dir / "a.mp4", "A")
        self.assertEqual((job.info["state"], job.info["stage"]), ("error", i18n.tl("a_unreadable")))
        with self.assertRaises(ValueError):
            add.add("//server/share/a.mp4", "A", quiet)

    def test_frame_on_screen_strip_and_peaks(self):
        file = self.dir / "a.mp4"
        make_video(file, [("yellow", 5), ("blue", 5)])
        d = library.find(add.add(file, "A", quiet, blocks((0, "One")))[0])
        tl = library.timeline(d)
        c = library.comment(d, dict(t=2, t_end=7, text="this", version=tl["version"]))
        self.wait(lambda: self.notes(d).count("On screen") == 2)
        self.assertEqual(len(list((d / "frames").iterdir())), 2)
        self.assertIn(c["id"], self.notes(d))
        self.wait(lambda: cuts.strip(d, tl, "peaks.bin") and cuts.strip(d, tl, "strip.jpg"))
        peaks = cuts.strip(d, tl, "peaks.bin").read_bytes()
        self.assertAlmostEqual(len(peaks), 1000, delta=12)
        self.assertGreater(max(peaks), 10)

    def wait(self, ready):
        end = time.monotonic() + 30
        while not ready():
            self.assertLess(time.monotonic(), end, "took too long")
            time.sleep(0.05)


class Server(Base):
    def setUp(self):
        super().setUp()
        self.folder = self.fake()
        (self.dir / "aaaa.mp4").write_bytes(b"0123456789")
        self.server = server.serve(open_browser=False, port=0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def ask(self, path, data=None, **headers):
        body = None if data is None else json.dumps(data).encode()
        request = urllib.request.Request(self.base + path, body, {"X-Grin-Key": self.server.key} | headers)
        try:
            with urllib.request.urlopen(request, timeout=10) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    def test_only_the_page_with_the_key(self):
        for headers in ({"X-Grin-Key": ""}, {"X-Grin-Key": "x"}, {"Origin": "http://evil.example"},
                        {"Host": "evil.example"}, {"Sec-Fetch-Site": "cross-site"}):
            self.assertEqual(self.ask("/api/videos", **headers)[0], 403, headers)
            self.assertEqual(self.ask("/api/video/x/comment", dict(t=1, text="a", version="aaaa"), **headers)[0], 403, headers)
        self.assertEqual(library.comments(self.folder), [])
        self.assertEqual(self.ask("/")[0], 200)
        self.assertNotIn(self.server.key.encode(), self.ask("/words.js", **{"X-Grin-Key": ""})[1])

    def test_routes(self):
        videos = json.loads(self.ask("/api/videos")[1])
        self.assertEqual([(v["id"], v["pending"]) for v in videos], [("x", 0)])
        video = json.loads(self.ask("/api/video/x")[1])
        self.assertEqual((video["id"], len(video["cut"]["clips"]), video["comments"]), ("x", 6, []))
        self.assertEqual(self.ask("/media/x/aaaa", Range="bytes=2-4"), (206, b"234"))
        for path in ("/media/x/zzzz", "/media/../aaaa", "/api/video/nope", "/api/video/..%2fx", "/strip/x/aaaa/timeline.json",
                     "/timeline.json", "/api"):
            self.assertEqual(self.ask(path)[0], 404, path)

    def test_bad_requests(self):
        for path, data, code in (("/api/video/x/comment", dict(t="a", text="b", version="aaaa"), 400), ("/api/video/x/comment", [], 400),
                                 ("/api/video/x/cut", dict(version="aaaa", rev=0), 400), ("/api/video/x/cut", dict(version="old"), 409),
                                 ("/api/video/x/decide", dict(action="accept"), 409), ("/api/video/x/other", {}, 404),
                                 ("/api/add", dict(action="create", title="A", key="made-up"), 400)):
            self.assertEqual(self.ask(path, data)[0], code, path)
        (self.folder / "comments.json").write_text("{", "utf-8")
        self.assertEqual(self.ask("/api/video/x")[0], 500)
        self.assertEqual(self.ask("/api/videos")[0], 200, "one damaged video does not hide the others")

    def test_two_servers_use_two_ports(self):
        other = server.serve(open_browser=False, port=self.server.server_port)
        self.addCleanup(other.server_close)
        self.addCleanup(other.shutdown)
        self.assertNotEqual(other.server_port, self.server.server_port)


class Frog(Base):
    def test_the_command_opens_one_server(self):
        try:
            from grin.ui.actions import Actions
        except ImportError:
            self.skipTest("needs tkinter")
        frog = mock.Mock(timeline=None)
        with mock.patch("webbrowser.open") as opened:
            Actions.open_timeline(frog)
            first = frog.timeline
            Actions.open_timeline(frog)
        self.addCleanup(first.server_close)
        self.addCleanup(first.shutdown)
        self.assertIs(frog.timeline, first)
        self.assertEqual([c.args for c in opened.call_args_list], [(first.url,)] * 2)


class Commands(Base):
    def grin(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["timeline", *args])
        return code, out.getvalue() + err.getvalue()

    def test_an_agent_reads_and_answers(self):
        c = self.say(self.fake())
        self.assertIn("1 open", self.grin("list")[1])
        self.assertIn("Greener", self.grin("notes", "x")[1])
        self.assertEqual(self.grin("answer", "x", c["id"], "Done"), (0, "Saved.\n"))
        self.assertIn("Done", self.grin("notes", "x")[1])
        for wrong in (("notes",), ("notes", "nope"), ("answer", "x", "nope", "a"), ("answer", "x"), ("add", "missing.mp4")):
            self.assertEqual(self.grin(*wrong)[0], 1, wrong)


if __name__ == "__main__":
    unittest.main()
