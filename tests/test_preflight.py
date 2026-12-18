"""Preflight scans use tiny local generated clips, never project media."""
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from grin import preflight, safety


class Preflight(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        config = patch.dict(os.environ, GRIN_HOME=str(self.root / "home"))
        config.start()
        self.addCleanup(config.stop)
        self.clip = self.root / "cut & clip.mkv"

    def test_rejects_nonlocal_and_invalid_inputs_before_launch(self):
        with patch.object(preflight, "_run") as run:
            for path in (Path("//host/share/bad.mov"), Path("relative.mp4"), self.root, self.root / "missing.mp4"):
                with self.assertRaises(ValueError):
                    preflight.scan(path)
            run.assert_not_called()

    def test_missing_program(self):
        self.clip.touch()
        with patch.object(safety, "find_program", return_value=None), self.assertRaises(OSError):
            preflight.scan(self.clip)

    def test_timeout(self):
        with patch.object(preflight, "TIMEOUT", 0.1), self.assertRaises(OSError):
            preflight._run([sys.executable, "-c", "import time; time.sleep(10)"])

    def test_stream_parser(self):
        output = b"""title: black_start:0 black_duration:3
[Parsed_freezedetect_1 @ 0x1] lavfi.freezedetect.freeze_start: 1.25
[Parsed_blackdetect_0 @ 0x0] black_start:0 black_end:0.5 black_duration:0.5
[Parsed_freezedetect_1 @ 0x1] lavfi.freezedetect.freeze_duration: 2
out_time_us=6000000
"""
        self.assertEqual(preflight._parse(io.BytesIO(output)), [
            dict(kind="black", start=0, duration=0.5), dict(kind="freeze", start=1.25, duration=2)])

    def generate(self, video, audio=None):
        ffmpeg = safety.find_program("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg unavailable")
        args = [ffmpeg, "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", video]
        if audio:
            args.extend(["-f", "lavfi", "-i", audio, "-c:a", "pcm_s16le"])
        subprocess.run([*args, "-c:v", "ffv1", str(self.clip)], check=True, timeout=15)

    def test_silent_black_frozen_clip(self):
        self.generate("color=c=black:size=64x64:r=10:d=2", "anullsrc=d=2")
        original = self.clip.read_bytes()
        rows = preflight.scan(self.clip)
        self.assertEqual({row["kind"] for row in rows}, {"silence", "black", "freeze"})
        for row in rows:
            self.assertAlmostEqual(row["start"], 0, delta=0.11)
            self.assertAlmostEqual(row["duration"], 2, delta=0.11)
        self.assertEqual(self.clip.read_bytes(), original)

    def test_moving_video_without_audio(self):
        self.generate("testsrc2=size=64x64:r=10:d=2")
        self.assertEqual(preflight.scan(self.clip), [])

    def test_disguised_playlist_fails(self):
        if not safety.find_program("ffmpeg"):
            self.skipTest("ffmpeg unavailable")
        self.clip.write_text("#EXTM3U\n#EXTINF:1\nmissing.ts\n")
        with self.assertRaises(OSError):
            preflight.scan(self.clip)
