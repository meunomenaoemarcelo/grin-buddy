"""Live previews with no microphone, models, downloads or AI clients."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from grin import live, review


class PreviewTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, GRIN_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        video = Path(tmp.name) / "review.mp4"
        video.touch()
        with patch.object(review, "probe", return_value={}):
            self.session = review.Review(video)
        self.session.start()

    def test_preview_does_not_change_saved_notes(self):
        with patch.object(review, "has_whisper", return_value=True), \
                patch.object(review, "load_model") as load, \
                patch.object(review, "transcribe", return_value=[(0.4, "One"), (1.3, "Two")]) as speech:
            for _ in range(2):
                self.assertEqual(live.preview(self.session, b"clip"), {"text": "One Two"})
            load.assert_called_once()
            self.assertEqual(speech.call_args.args[0].read(), b"clip")
        self.session.stop(dict(track=[], typed=[{"t": 1, "text": "My note"}]))
        self.assertEqual([n["text"] for n in self.session.notes], ["My note"])
        self.assertIsNone(self.session.preview)
        with self.assertRaises(ValueError):
            live.preview(self.session, b"late")

    def test_unavailable(self):
        with patch.object(review, "has_whisper", return_value=False):
            self.assertTrue(live.preview(self.session, b"clip")["unavailable"])
        with patch.object(review, "has_whisper", return_value=True), \
                patch.object(review, "load_model", side_effect=OSError("offline")), self.assertLogs():
            self.assertTrue(live.preview(self.session, b"clip")["unavailable"])
        self.assertEqual(self.session.state, "recording")
        for blob in (b"", bytes(1024 * 1024 + 1)):
            with self.assertRaises(ValueError):
                live.preview(self.session, blob)

    def test_slow_model_does_not_block_stop_or_publish_into_new_session(self):
        entered, release = threading.Event(), threading.Event()

        def slow(*args, **kwargs):
            entered.set()
            release.wait(3)
            return [(0.0, "old")]

        with patch.object(review, "has_whisper", return_value=True), patch.object(review, "load_model"), \
                patch.object(review, "transcribe", side_effect=slow), ThreadPoolExecutor(1) as pool:
            result = pool.submit(live.preview, self.session, b"clip")
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(live.preview(self.session, b"next"), {"busy": True})
                self.session.stop(dict(track=[], typed=[]))
                self.session.start()
            finally:
                release.set()
            self.assertEqual(result.result(timeout=2), {"text": ""})
