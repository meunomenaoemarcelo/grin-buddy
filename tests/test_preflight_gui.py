import os
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from grin import store
from tkhelp import new_tk


class PreflightWindow(unittest.TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict(os.environ, GRIN_HOME=home.name)
        env.start()
        self.addCleanup(env.stop)
        store.configure(setup_done=True, language="en")
        from grin.ui import Window
        root = new_tk(self)
        self.addCleanup(root.destroy)
        root.withdraw()
        self.w = Window(root, live=False)

    def click(self, title):
        self.w.build()
        for kind, group in self.w.rows:
            if kind == "buttons":
                for name, action, _ in group:
                    if name == title:
                        return action()
        self.fail(title)

    def lines(self):
        self.w.build()
        return " ".join(row[0] for kind, row in self.w.rows if kind == "line")

    def test_background_and_paging(self):
        release = threading.Event()
        threads = []

        def scan(video):
            threads.append(threading.get_ident())
            release.wait(4)
            return [{"kind": "silence", "start": n, "duration": 1.5} for n in range(7)]

        self.w.open("review")
        self.click("Preflight")
        with patch("tkinter.filedialog.askopenfilename", return_value="test.mp4") as pick, \
                patch("grin.preflight.scan", side_effect=scan):
            try:
                self.click("Choose video")
                self.assertIn("Scanning", self.lines())
                self.click("Back")
                self.w.command("preflight")
                self.assertIn("Scanning", self.lines())
                pick.assert_called_once()
            finally:
                release.set()
            self.w.scan_job.result(timeout=3)
        self.assertNotEqual(threads, [threading.get_ident()])
        self.assertIn("00:00:00.000", self.lines())
        self.click("1/2 >")
        self.assertIn("00:00:06.000", self.lines())
        self.w.escape()
        self.assertIsNone(self.w.mode)

    def test_failure_and_retry(self):
        self.w.command("preflight")
        with patch("tkinter.filedialog.askopenfilename", return_value="test.mp4"), \
                patch("grin.preflight.scan", side_effect=[OSError("FFmpeg missing"), []]):
            self.click("Choose video")
            self.w.scan_job.result(timeout=3)
            self.assertIn("FFmpeg missing", self.lines())
            self.click("Choose video")
            self.w.scan_job.result(timeout=3)
            self.assertIn("No matching segments", self.lines())
