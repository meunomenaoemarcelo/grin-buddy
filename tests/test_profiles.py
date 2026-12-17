"""Adapter acceptance tests with a synthetic review and temporary output files."""
import io
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from tkhelp import new_tk
from unittest import mock

from grin import adapters, apps, cli, i18n, progress, run, store, watch


CASES = {
    "premiere": ("Adobe Premiere Pro 2022", "avi"),
    "aftereffects": ("Adobe After Effects 2025", "exr"),
    "encoder": ("Adobe Media Encoder 2026", "mp4"),
    "resolve": ("DaVinci Resolve Studio", "mov"),
    "finalcut": ("Final Cut Pro", "mov"),
    "avid": ("Avid Media Composer 2025.6", "mxf"),
    "capcut": ("CapCut", "mp4"),
    "photoshop": ("Adobe Photoshop 2026", "png"),
    "lightroom": ("Adobe Photoshop Lightroom Classic", "jpg"),
    "illustrator": ("Adobe Illustrator 2024", "svg"),
    "audition": ("Adobe Audition 2024", "wav"),
    "protools": ("Avid Pro Tools", "aiff"),
    "logic": ("Logic Pro X", "aif"),
    "ableton": ("Ableton Live 12 Suite", "flac"),
    "reaper": ("REAPER (x64)", "wav"),
    "audacity": ("Audacity 3.7.9", "ogg"),
    "blender": ("Blender 5.2.3", "png"),
    "cinema4d": ("Maxon Cinema 4D R25", "exr"),
    "obs": ("OBS Studio", "mkv"),
    "handbrake": ("HandBrake 1.11", "m4v"),
}


class Profiles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = mock.patch.dict(os.environ, GRIN_HOME=str(self.root / "home"))
        env.start()
        self.addCleanup(env.stop)

    def review(self):
        folder = store.folder("reviews") / "sample"
        store.write(store.home() / "latest-review.json", {"folder": str(folder)})
        store.write(folder / "review.json", dict(video=str(self.root / "cut.mp4"), video_name="cut.mp4",
                    fps=29.97, duration=4, start="01:00:00:00",
                    notes=[dict(t=3, text="Fim"), dict(t=1.25, text="Ação\t& céu")]))

    def test_detection_and_manual_exports(self):
        self.review()
        self.assertEqual(CASES.keys(), adapters.REGISTRY.keys())
        self.assertEqual(apps.identify("Adobe Lightroom"), "Adobe Lightroom")
        for key, (name, _) in CASES.items():
            with self.subTest(key=key), mock.patch("sys.stdout", io.StringIO()) as out:
                self.assertEqual(apps.identify(name), adapters.REGISTRY[key].name)
                self.assertIsNone(apps.identify(name + " Plugin"))
                self.assertEqual(cli.main(["apps", "--notes", key]), 0)
                path = Path(out.getvalue().strip())
                self.assertTrue(path.is_relative_to(store.home() / "exports"))
                body = path.read_text("utf-8")
                self.assertLess(body.index("Ação"), body.index("Fim"))
                if key in ("lightroom", "photoshop", "illustrator"):
                    self.assertIn("[ ]", body)
                    self.assertNotIn("1.250", body)
                if key in ("protools", "avid"):
                    self.assertIn("01:00:01:07", body)
                if key in ("aftereffects", "cinema4d", "finalcut", "blender"):
                    self.assertIn("1.250 s  37", body)
                self.assertNotEqual(adapters.export_latest(key), path)
        self.assertFalse(adapters.choices())
        self.assertFalse(watch.subscriptions())

    def test_watch_every_profile(self):
        for key, (_, ext) in CASES.items():
            with self.subTest(key=key):
                folder = self.root / key
                folder.mkdir()
                (folder / ("old." + ext)).write_bytes(b"old")
                watcher = watch.Watcher()
                self.assertEqual(cli.main(["apps", "--watch", key, str(folder)]), 0)
                watcher.folders(0)
                path = folder / (key + "." + ext.upper())
                path.write_bytes(b"sample")
                (folder / "bad.tmp").write_bytes(b"partial")
                watcher.folders(1)
                job, = [j for j in progress.items() if j["state"] == "running"]
                self.assertEqual(job["name"], path.name)
                watcher.folders(1 + watch.QUIET)
                stable, = [j for j in progress.items() if j["id"] == job["id"]]
                self.assertIsNone(stable["pct"])
                self.assertEqual(stable["step"], i18n.t("stable"))
                self.assertEqual(cli.main(["apps", "--unwatch", key]), 0)
                path.write_bytes(b"longer sample")
                watcher.folders(30)
                self.assertFalse(watcher.files)
                self.assertEqual(path.read_bytes(), b"longer sample")
        self.assertEqual(len(progress.items()), 20)

    def test_opt_in_and_revocation(self):
        for invalid in ("relative", "//example/public", str(self.root / "..")):
            with self.assertRaises(ValueError):
                watch.subscribe("obs", invalid)
        watcher = watch.Watcher()
        watcher.folders(0)
        self.assertFalse(watcher.filters)
        for key in ("logic", "reaper"):
            watch.subscribe(key, str(self.root))
        watcher.folders(1)
        (self.root / "mix.wav").touch()
        (self.root / "image.jpg").write_bytes(b"ignored")
        watcher.folders(2)
        (self.root / "mix.wav").write_bytes(b"wave")
        watcher.folders(3)
        self.assertEqual(len(progress.items()), 1)
        watch.subscribe("logic")
        watcher.folders(4)
        self.assertEqual(len(progress.items()), 1)
        watch.subscribe("reaper")
        watcher.folders(5)
        self.assertFalse(progress.items())

    def test_obs_script(self):
        host = mock.Mock()
        with mock.patch.dict(sys.modules, obspython=host):
            bridge = runpy.run_path(str(Path(apps.__file__).with_name("obs_bridge.py")))
        bridge["script_load"](None)
        event = host.obs_frontend_add_event_callback.call_args.args[0]
        event(host.OBS_FRONTEND_EVENT_RECORDING_STARTED)
        self.assertFalse(progress.items())
        adapters.save({"obs"})
        event(host.OBS_FRONTEND_EVENT_RECORDING_STARTED)
        event(host.OBS_FRONTEND_EVENT_RECORDING_PAUSED)
        bridge["heartbeat"]()
        self.assertEqual(progress.items()[0]["step"], i18n.t("paused"))
        event(host.OBS_FRONTEND_EVENT_RECORDING_UNPAUSED)
        event(host.OBS_FRONTEND_EVENT_RECORDING_STOPPED)
        job, = progress.items()
        self.assertEqual(job["state"], "ok")
        self.assertIsNone(job["pct"])
        event(host.OBS_FRONTEND_EVENT_RECORDING_STARTED)
        adapters.save(set())
        bridge["script_unload"]()
        self.assertEqual(progress.items(), [job])
        host.timer_remove.assert_called_once()

    def test_aerender(self):
        reader = run.Reader(["aerender.exe"])
        self.assertIsNone(reader.read("PROGRESS: 0:00:01:00 (25)"))
        reader.read("PROGRESS: Duration: 0:00:02:00 (50 Frames)")
        self.assertEqual(reader.read("PROGRESS: 0:00:01:00 (25): 1 Seconds"), 50)
        self.assertIsNone(reader.read("output 100% 30/40"))
        self.assertLess(reader.read("PROGRESS: 0:00:01:24 (50)"), 100)

    def test_profile_pages(self):
        from grin.ui import Window
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.withdraw()
        window = Window(root, live=False)
        for lang in i18n.LANGUAGES:
            store.configure(language=lang)
            for page in range(4):
                window.profiles(page)
                self.assertEqual(len(window.rows), 6)
            for key in CASES:
                window.profiles(0, key)
                self.assertEqual(window.rows[0][1][0], adapters.REGISTRY[key].name)
        self.assertFalse(watch.subscriptions())
