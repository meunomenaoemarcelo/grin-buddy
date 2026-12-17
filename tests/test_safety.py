import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from grin import safety


class ProgramSearch(unittest.TestCase):
    def test_current_directory_is_never_searched(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ):
            root = Path(temp)
            trusted = root / "bin"
            trusted.mkdir()
            filename = "fakeprog.exe" if os.name == "nt" else "fakeprog"
            shutil.copy(sys.executable, root / filename)
            os.environ.pop("NoDefaultCurrentDirectoryInExePath", None)
            os.environ["PATH"] = os.pathsep.join(["", ".", "bin", temp, str(trusted)])
            previous = Path.cwd()
            try:
                os.chdir(root)
                self.assertIsNone(safety.find_program("fakeprog"))
                self.assertIsNone(safety.find_program(filename))
                env = dict(os.environ, GRIN_HOME=temp, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
                result = subprocess.run([sys.executable, "-m", "grin", "run", "--", "fakeprog", "--version"],
                                        env=env, capture_output=True, timeout=15)
                self.assertEqual(result.returncode, 127, result.stderr)
                self.assertEqual(result.stdout, b"")
                shutil.copy(sys.executable, trusted / filename)
                self.assertEqual(safety.find_program("fakeprog"), str(trusted / filename))
                self.assertIsNone(safety.find_program("bin/" + filename))
            finally:
                os.chdir(previous)

    @unittest.skipUnless(os.name == "nt", "Windows program extensions")
    def test_batch_files_refused_even_by_absolute_path(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, PATH=temp):
            for suffix in [".CMD", ".bat", ".ps1"]:
                path = Path(temp) / ("fakeprog" + suffix)
                path.touch()
                self.assertIsNone(safety.find_program(str(path)))
                self.assertIsNone(safety.find_program(path.name))
                self.assertIsNone(safety.find_program("fakeprog"))
