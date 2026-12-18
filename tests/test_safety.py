import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from grin import safety, state


class ProgramSearch(unittest.TestCase):
    def test_current_directory_is_never_searched(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ):
            root = Path(temp).resolve()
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
                self.assertEqual(safety.find_program("bin/" + filename), str(trusted / filename))
                self.assertEqual(safety.find_program("./" + filename), str(root / filename))
            finally:
                os.chdir(previous)

    def test_default_search_path_when_path_unset(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ), patch.object(os, "defpath", temp):
            os.environ.pop("PATH", None)
            path = Path(temp) / ("render.exe" if os.name == "nt" else "render")
            shutil.copy(sys.executable, path)
            self.assertEqual(safety.find_program("render"), str(path))

    def test_quotes_in_search_path(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ):
            folder = Path(temp) / ('bin' if os.name == "nt" else 'bin"')
            folder.mkdir()
            path = folder / ("render.exe" if os.name == "nt" else "render")
            shutil.copy(sys.executable, path)
            os.environ["PATH"] = f'"{folder}"' if os.name == "nt" else str(folder)
            self.assertEqual(safety.find_program("render"), str(path))

    @unittest.skipUnless(os.name == "nt", "Windows program extensions")
    def test_absolute_path_extensions(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / "render"
            for ext in (".com", ".exe"):
                path = base.with_suffix(ext)
                shutil.copy(sys.executable, path)
                self.assertEqual(safety.find_program(str(base)), str(path))

    @unittest.skipUnless(os.name == "nt", "Windows program extensions")
    def test_batch_files_refused_even_by_absolute_path(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, PATH=temp):
            for suffix in [".CMD", ".bat", ".ps1"]:
                path = Path(temp) / ("fakeprog" + suffix)
                path.touch()
                self.assertIsNone(safety.find_program(str(path)))
                self.assertIsNone(safety.find_program(path.name))
                self.assertIsNone(safety.find_program("fakeprog"))


class Paths(unittest.TestCase):
    def test_network_prefixes(self):
        for platform in ("linux", "win32"):
            with patch.object(sys, "platform", platform):
                self.assertTrue(safety.network_path("//host/share"))
                for prefix in ("/\\", "\\/", "\\\\"):
                    self.assertEqual(safety.network_path(prefix + "host/share"), platform == "win32")

    def test_state_paths_preserve_spaces_and_escape_controls(self):
        folder = "Film  Final\u00a0A"
        project = dict(folder=folder, current_file=folder + "/a.blend", name="Film", stopped="", next="", decisions=[])
        review = dict(folder=folder + "/notes", video=folder + "/a\n\u202e\u2028.mov", notes=1)
        with patch.object(state, "snapshot", return_value=dict(project=project, last_review=review, jobs=[], questions=[])):
            lines = state.text().splitlines()
        self.assertIn(f"- folder: {folder}", lines)
        self.assertIn(f"- current file: {folder}/a.blend", lines)
        self.assertIn(rf"- 1 notes on {folder}/a\n\u202e\u2028.mov ({folder}/notes)", lines)
