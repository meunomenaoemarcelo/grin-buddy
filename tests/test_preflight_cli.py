import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from grin import cli


FINDINGS = [
    {"start": 59.9999, "duration": 1.25, "kind": "black"},
    {"start": 90.123, "duration": 2.0, "kind": "silence"},
    {"start": 3600, "duration": 3.0, "kind": "freeze"},
]


class PreflightCommand(unittest.TestCase):
    def invoke(self, *args, hits=None, error=None, lang="en"):
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, GRIN_HOME=home), \
                patch("grin.i18n.language", return_value=lang), \
                patch("grin.preflight.scan", return_value=hits, side_effect=error) as scan, \
                patch("sys.stdout", out), patch("sys.stderr", err):
            result = cli.main(["preflight", "test video.mp4", *args])
            scan.assert_called_once_with(Path("test video.mp4").absolute())
        return result, out.getvalue(), err.getvalue()

    def test_json(self):
        for hits in ([], FINDINGS):
            result, out, err = self.invoke("--json", hits=hits, lang="pt")
            self.assertEqual((result, json.loads(out), err), (0, hits, ""))

    def test_readable(self):
        result, out, err = self.invoke(hits=FINDINGS, lang="pt")
        self.assertEqual((result, err), (0, ""))
        for sample in ("00:01:00.000", "1.250 s", "00:01:30.123", "01:00:00.000", "Silêncio", "Imagem congelada"):
            self.assertIn(sample, out)
        self.assertIn("No matching segments", self.invoke(hits=[])[1])

    def test_errors_only_on_stderr(self):
        for exc in (ValueError("invalid file"), OSError("FFmpeg failed")):
            result, out, err = self.invoke("--json", error=exc)
            self.assertEqual((result, out), (1, ""))
            self.assertIn(str(exc), err)
        self.assertIn("FFmpeg", self.invoke(error=FileNotFoundError())[2])
