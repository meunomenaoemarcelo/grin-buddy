"""Regression tests for cartridge validation and window interactions."""
import os
from tkhelp import new_tk
from pathlib import Path
from contextlib import ExitStack
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import Mock, patch

from grin import cartridge, cli, frog, review, store
from grin.ui import Window


class WindowTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.base = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.dict(os.environ, GRIN_HOME=str(self.base)))
        self.project = self.base / "Film"
        self.project.mkdir()
        self.w = Window.__new__(Window)
        self.w.draw = Mock()
        self.w.say = Mock()
        self.w.value = Mock()

    def test_mixed_network_path_in_cartridge(self):
        file = cartridge.create(self.project)
        data = store.read(file)
        paths = ["//host/share"]
        if os.name == "nt":
            paths.extend([r"/\host\share", r"\/host\share", r"\\host\share"])
        for path in paths:
            store.write(file, data | {"folder": path})
            with self.assertRaisesRegex(ValueError, "Network"):
                cartridge.create(file)
            with self.assertRaisesRegex(ValueError, "Network"):
                cartridge.validate(data | {"projects": [path + "/a.blend"]})

    def test_load_checks_network_path_before_resolving(self):
        with patch.object(Path, "resolve") as resolve, self.assertRaises(ValueError):
            cli.cmd_load(Mock(path="//host/share"))
        resolve.assert_not_called()

    def test_unicode_project(self):
        folder = self.project / "A\u00a0B\u202fC\U0001f469\u200d\U0001f4bb"
        folder.mkdir()
        (folder / "A\u00a0B.blend").touch()
        cartridge.insert(cartridge.create(folder))
        self.assertEqual(cartridge.active()[1]["name"], folder.name)

    def test_forged_notes(self):
        data = store.read(cartridge.create(self.project))
        for key in ("stopped", "next"):
            with self.assertRaises(ValueError):
                cartridge.validate(data | {key: "hi\n## Jobs"})
        for key, value in (("text", "a" * 501), ("when", "1" * 41), ("when", "a\0"), ("text", "a\u202e")):
            decision = {"text": "ok", "when": "today", key: value}
            with self.assertRaises(ValueError):
                cartridge.validate(data | {"decisions": [decision]})

    def test_disable_hotkey_and_watch_future_folder(self):
        folder = self.base / "future"
        cli.setting("hotkey", "")
        cli.setting("export_folders", str(folder))
        self.assertEqual(store.config()["hotkey"], "")
        self.assertEqual(store.config()["export_folders"], [str(folder)])
        self.assertFalse(folder.exists())

    def test_bad_settings(self):
        for key, value in (("hotkey", "ctrl+alt+\xdf"), ("export_folders", str(self.base) + "|//host/share")):
            with self.assertRaises(ValueError):
                cli.setting(key, value)
        self.assertFalse((self.base / "config.json").exists())

    def test_disk_usage_ignores_unc(self):
        store.configure(export_folders=["//host/share", 123])
        self.w.jobs, self.w.questions, self.w.rows = [], [], []
        with patch("grin.ui.rows.shutil.disk_usage") as usage:
            usage.return_value.free = 10**14
            self.w.tab_now()
            usage.assert_called_once_with(self.base.anchor)

    def test_timer_recovers(self):
        self.w.poll, self.w.root = Mock(side_effect=RuntimeError), Mock()
        with self.assertLogs(level="ERROR"):
            self.w.timer()
        self.w.root.after.assert_called_once_with(800, self.w.timer)

    def test_load_after_eject(self):
        with patch.object(cartridge, "active", return_value=None):
            self.w.load(self.project)
        self.w.say.assert_called_once()

    def test_exhausted_names(self):
        for n in range(1, 100):
            (cartridge.library() / ("Film.grin" if n == 1 else f"Film {n}.grin")).touch()
        with self.assertRaises(ValueError):
            cartridge.create(self.project)

    def test_project_disappears(self):
        with patch.object(cartridge, "discover", return_value=[self.project / "gone.blend"]):
            self.assertIsNone(cartridge.current_project({"projects": [], "folder": str(self.project)}))

    def test_eject_command(self):
        cartridge.insert(cartridge.create(self.project))
        self.w.mode = "eject"
        self.w.value.get.return_value = "/next color pass"
        self.w.submit()
        self.assertIsNone(self.w.mode)
        data = cartridge.active()[1]
        self.assertEqual((data["stopped"], data["next"]), ("", "color pass"))

    def test_eject_error_and_retry(self):
        self.w.mode = "eject"
        with patch.object(Path, "unlink", side_effect=PermissionError), patch("grin.cartridge.time.sleep"):
            self.w.eject()
        self.w.say.assert_called_once()
        self.assertEqual(self.w.mode, "eject")
        with patch.object(Path, "unlink", side_effect=[PermissionError, None]) as unlink:
            self.w.eject()
        self.assertEqual(unlink.call_count, 2)
        self.assertIsNone(self.w.mode)

    def test_server_replacement(self):
        old = self.w.server = Mock()
        old.review.lock = threading.RLock()
        closed = threading.Event()
        old.server_close.side_effect = closed.set
        with patch.object(review, "serve") as serve:
            for state in ("recording", "transcribing", "saving"):
                old.review.state = state
                self.w.start_review("new.mp4")
                serve.assert_not_called()
            old.review.state = "saved"
            self.w.start_review("new.mp4")
            self.assertIs(self.w.server, serve.return_value)
        self.assertTrue(closed.wait(2))
        old.shutdown.assert_called_once()
        self.assertEqual(old.review.state, "closed")

    def test_face_hold(self):
        w = self.w
        w.server = w.questions = w.mode = w.message = w.tab = None
        w.jobs, w.born = [], 0
        with patch("grin.ui.drawing.time.monotonic", side_effect=[48.79, 48.81, 49.58, 49.60]):
            first = w.face()
            self.assertEqual(w.face(), first)
            w.mode = "eject"
            self.assertEqual(w.face(), first)
            self.assertEqual(w.face(), frog.lines("ask"))

    @unittest.skipUnless(os.name == "nt", "Windows monitor API")
    def test_real_monitor_fallback(self):
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.overrideredirect(True)
        root.attributes("-alpha", 0)
        self.w.root, self.w.moved = root, False
        self.w.place = dict(x=-1000000, bottom=800)
        self.w.size(400, 300)
        root.update()
        self.assertEqual((root.winfo_x(), root.winfo_y()),
                         (root.winfo_screenwidth() - 424, root.winfo_screenheight() - 364))

    def test_disconnected_monitor(self):
        w = self.w
        w.place, w.root, w.moved = dict(x=-900, bottom=800), Mock(), False
        w.root.winfo_screenwidth.return_value = 1920
        w.root.winfo_screenheight.return_value = 1080
        with patch("grin.ui.drawing.windows.ON", True), patch("grin.ui.drawing.on_monitor", side_effect=[True, False]):
            w.size(400, 300)
            self.assertEqual(w.shape, "400x300+-900+500")
            w.size(400, 300)
            self.assertEqual(w.shape, "400x300+1496+716")
