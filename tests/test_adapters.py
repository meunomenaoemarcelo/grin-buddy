"""Local synthetic reviews, hosts and progress streams. No installed editors required."""
import io
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from tkhelp import new_tk
from unittest import mock
import xml.etree.ElementTree as ET

from grin import adapters, apps, i18n, markers, progress, store, watch
from grin.adapters import audacity, blender, handbrake, premiere, resolve
from grin.run import run


class Adapters(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patch = mock.patch.dict(os.environ, GRIN_HOME=str(self.root / "home"))
        patch.start()
        self.addCleanup(patch.stop)
        self.review = dict(notes=[dict(t=1.25, text="Ação\tno céu", by="me")], start="01:00:00:00",
                           video=str(self.root / "x & y.mp4"), video_name="x & y.mp4", fps=29.97,
                           duration=10, width=720, height=480)

    def test_resolve_bytes(self):
        self.review.update(fps=24, notes=[dict(t=1.25, text="a|b")])
        name, body = resolve.export(self.review)
        self.assertEqual(name, "markers-resolve.edl")
        self.assertEqual(body.encode(), b"TITLE: GRIN\nFCM: NON-DROP FRAME\n\n"
                         b"001  001      V     C        01:00:01:06 01:00:01:07 01:00:01:06 01:00:01:07\n"
                         b" |C:ResolveColorYellow |M:a/b |D:1\n")
        with self.assertRaises(ValueError):
            markers.start_frames("01:00:00;00", 29.97)

    def test_premiere(self):
        self.review["notes"] = [dict(t=1001, text="<&>")]
        name, body = premiere.export(self.review)
        self.assertEqual(name, "markers-premiere.xml")
        doc = ET.fromstring(body)
        self.assertEqual(doc.get("version"), "4")
        for tag, value in (("marker/in", "30000"), ("marker/comment", "<&>"), ("width", "720"),
                           ("height", "480"), ("ntsc", "TRUE"), ("channelcount", "2"),
                           ("pathurl", Path(self.review["video"]).as_uri())):
            self.assertEqual(doc.findtext(".//" + tag), value)

    def test_labels_require_explicit_choice(self):
        self.assertNotIn("labels-audacity.txt", markers.export(self.root / "a", self.review))
        adapters.save({"audacity", "unknown"})
        self.assertEqual(adapters.choices(), {"audacity"})
        markers.export(self.root / "b", self.review)
        self.assertEqual((self.root / "b/labels-audacity.txt").read_bytes(),
                         "1.250000\t1.250000\tAção no céu\n".encode())
        self.review["notes"][0]["text"] = "a\r\nb"
        self.assertTrue(audacity.export(self.review)[1].endswith("a b\n"))
        store.write(store.home() / "adapters.json", {"schema": 999, "audacity": True})
        self.assertFalse(adapters.choices())

    def test_gui_is_not_cli(self):
        with mock.patch.dict(os.environ, PATH=str(self.root), ProgramFiles=str(self.root)):
            (self.root / "HandBrake.exe").touch()
            self.assertFalse(apps.has_cli())
            exe = self.root / ("HandBrakeCLI.exe" if sys.platform == "win32" else "HandBrakeCLI")
            exe.touch(mode=0o755)
            self.assertTrue(apps.has_cli())

    def test_two_pass_stream(self):
        r = handbrake.Reader()
        for bad in ('Progress: {', 'broken', 'Progress: []', 'Progress: {"Working":null}',
                    'Progress: {"State":"WORKING","Working":{"Pass":0,"PassCount":0,"Progress":1}}'):
            self.assertFalse(r.read(bad))
        self.assertFalse(r.read('Progress: {"State":"WORKING",'))
        self.assertTrue(r.read('"Working":{"Pass":1,"PassCount":2,"Progress":1}}'))
        self.assertEqual(r.pct, 50)
        self.assertFalse(r.done)
        r.read('Progress: {"State":"WORKING","Working":{"Pass":2,"PassCount":2,"Progress":0.5}}')
        self.assertEqual(r.pct, 75)
        r.read('Progress: {"State":"WORKDONE","WorkDone":{"Error":1}}')
        self.assertFalse(r.done)
        r.read('Progress: {"State":"WORKDONE","WorkDone":{"Error":0}}')
        self.assertTrue(r.done)

    def test_no_implicit_conversion_or_overwrite(self):
        with mock.patch("subprocess.Popen") as launch, mock.patch("grin.safety.find_program", return_value="HandBrakeCLI"):
            with self.assertRaises(ValueError):
                run(["HandBrakeCLI", "-o", str(self.root / "new.mp4")])
            adapters.save({"handbrake"})
            with self.assertRaises(ValueError):
                run(["HandBrakeCLI", "-o", __file__])
            launch.assert_not_called()

    def test_handbrake_exit_and_interrupt(self):
        adapters.save({"handbrake"})
        with mock.patch("subprocess.Popen") as launch, mock.patch("grin.safety.find_program", return_value="HandBrakeCLI"), \
                mock.patch("sys.stdout", io.StringIO()):
            proc = launch.return_value.__enter__.return_value
            proc.stdout = [b'Progress: {"State":"WORKDONE","WorkDone":{"Error":0}}']
            proc.wait.return_value = 3
            cmd = ["HandBrakeCLI", "-o", str(self.root / "new.mp4")]
            self.assertEqual(run(cmd), 3)
            self.assertEqual(progress.items()[0]["state"], "error")
            proc.stdout = mock.MagicMock()
            proc.stdout.__iter__.side_effect = KeyboardInterrupt
            self.assertEqual(run(cmd), 130)
            proc.terminate.assert_called_once()
            self.assertEqual(progress.items()[0]["step"], i18n.t("cancelled"))

    def test_no_duplicate_folder_job(self):
        adapters.save({"handbrake"})
        store.configure(export_folders=[str(self.root)])
        path = self.root / "out.mp4"
        path.touch()
        watcher = watch.Watcher()
        watcher.folders(time.time())
        progress.mark("handbrake-" + progress.output_key(path), source="handbrake")
        path.write_bytes(b"test")
        watcher.folders(time.time())
        self.assertEqual(len(progress.items()), 1)

    def test_blender_terminal_events_and_revocation(self):
        blender.start(None)
        self.assertFalse(progress.items())
        adapters.save({"blender"})
        blender.start(None)
        blender.cancel(None)
        blender.finish(None)
        self.assertEqual([j["state"] for j in progress.items()], ["error"])
        blender.start(None)
        blender.finish(None)
        self.assertCountEqual([j["state"] for j in progress.items()], ["ok", "error"])
        blender.start(None)
        adapters.save(set())
        self.assertFalse(any(j["state"] == "running" for j in progress.items()))
        with mock.patch.object(progress, "mark") as mark:
            blender.finish(None)
            blender.start(None)
            mark.assert_not_called()

    def test_consent_in_both_languages(self):
        from grin.ui import Window
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.withdraw()
        with mock.patch.object(apps, "detect", return_value=["Blender", "HandBrake", "Audacity"]) as detect:
            w = Window(root, live=False)
            w.command("apps")
            detect.assert_not_called()
            for lang in i18n.LANGUAGES:
                store.configure(language=lang)
                w.find_apps()
                self.assertEqual(w.selected, set())
                self.assertTrue(w.missing_cli)
                self.assertNotIn("handbrake", w.offered)
                w.toggle_app("blender")
                w.escape()
                self.assertFalse(adapters.choices())
                w.find_apps(True)
                w.toggle_app("audacity")
                w.enable_apps()
                self.assertEqual(adapters.choices(), {"audacity"})
                w.disable_app("audacity")
                self.assertFalse(adapters.choices())

    def test_fast_render_notifies_once(self):
        from grin.ui import Window
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.withdraw()
        w = Window(root, live=False)
        adapters.save({"blender"})
        w.live = True
        with mock.patch("grin.windows.toast") as toast:
            blender.start(None)
            blender.finish(None)
            w.refresh()
            w.refresh()
            toast.assert_called_once_with(i18n.t("toast_ok"), i18n.t("blender_name"))
            blender.start(None)
            w.refresh()
            blender.cancel(None)
            w.refresh()
            self.assertEqual(toast.call_count, 2)
            toast.assert_called_with(i18n.t("cancelled"), i18n.t("blender_name"))
