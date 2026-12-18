from contextlib import ExitStack
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from grin import review, store


class ReviewRetry(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        home = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.dict(os.environ, GRIN_HOME=home))
        video = Path(home) / "cut.mp4"
        video.touch()
        with patch.object(review, "probe", return_value={}):
            self.session = review.Review(video)
        self.session.start()
        self.payload = dict(track=[], typed=[dict(t=t, text=str(t)) for t in range(3)])
        self.data = dict(start="00:00:00:00", fps=24, notes=self.payload["typed"])

    def test_stop_after_lost_response_preserves_edits(self):
        self.session.stop(self.payload)
        with patch.object(review.safety, "find_program", return_value=None):
            self.session.save(dict(self.data, notes=[]))
        self.session.stop(self.payload)
        self.assertEqual(self.session.state, "saved")
        self.assertEqual(self.session.notes, [])

    def test_repeated_stop_starts_one_transcriber(self):
        self.session.audio(b"audio")
        with patch.object(review, "has_whisper", return_value=True), patch("threading.Thread.start") as start:
            self.session.stop(self.payload)
            self.session.stop(self.payload)
            start.assert_called_once()
        self.assertEqual(self.session.state, "transcribing")

    @patch.object(review.safety, "find_program", return_value="ffmpeg")
    def test_retry_after_deadline(self, _find):
        self.session.stop(self.payload)
        seeks = []

        def extract(args, **kwargs):
            seeks.append(args[args.index("-ss") + 1])
            Path(args[-1]).write_bytes(b"jpg")

        with patch.object(review.subprocess, "run", side_effect=extract):
            with patch.object(review.time, "monotonic", side_effect=[0, 1, 60]):
                self.session.save(self.data)
            self.assertEqual(self.session.describe()["pending_frames"], 2)
            self.assertEqual(len(store.read(self.session.folder / "review.json")["notes"]), 3)
            self.session.save(self.data)
        self.assertEqual(seeks, ["0.000", "1.000", "2.000"])
        self.assertEqual(self.session.describe()["pending_frames"], 0)
        for note in store.read(self.session.folder / "review.json")["notes"]:
            self.assertTrue((self.session.folder / note["frame"]).is_file())

    def test_timeout_includes_interrupted_frame(self):
        self.session.stop(self.payload)
        with patch.object(review.safety, "find_program", return_value="ffmpeg"), \
                patch.object(review.subprocess, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 1)):
            self.session.save(self.data)
        self.assertEqual(self.session.describe()["pending_frames"], 3)
