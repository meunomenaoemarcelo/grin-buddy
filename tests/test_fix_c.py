import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from grin import run, watch, windows


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = mock.patch.dict(os.environ, GRIN_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)

    @unittest.skipUnless(sys.platform == "win32", "Windows batch handling")
    def test_no_batch_launch(self):
        with mock.patch("subprocess.Popen") as launch, mock.patch("grin.adapters.choices", return_value={"handbrake"}), \
                mock.patch("sys.stderr"):
            for filename in ("encode.bat", "HandBrakeCLI.CMD"):
                path = self.root / filename
                path.touch()
                if filename.startswith("HandBrake"):
                    with self.assertRaises(ValueError):
                        run.run([str(path), "-o", str(self.root / "new.mp4")])
                else:
                    self.assertEqual(run.run([str(path)]), 127)
            launch.assert_not_called()

    def test_pipe_and_progress_write_errors_still_drain(self):
        with mock.patch("sys.stdout") as out, mock.patch("grin.progress.mark") as mark:
            out.buffer.write.side_effect = BrokenPipeError
            mark.side_effect = [None, PermissionError(), None]
            self.assertEqual(run.run([sys.executable, "-c", "print('x'*200000)"]), 0)
            out.buffer.write.assert_called_once()
            self.assertEqual(mark.call_args.args[4], "ok")

    def test_reader_failure_reaps_child(self):
        with mock.patch("subprocess.Popen") as launch, mock.patch("grin.progress.mark") as mark:
            proc = launch.return_value.__enter__.return_value
            proc.stdout.read1.side_effect = RuntimeError
            with self.assertRaises(RuntimeError):
                run.run([sys.executable])
            proc.terminate.assert_called_once()
            proc.wait.assert_called_once()
            self.assertEqual(mark.call_args.args[4], "error")

    def test_ancestor_command(self):
        for args in (["grin.exe", "run"], ["python", "grin.py", "run"], ["python", "-m", "grin", "run"]):
            self.assertTrue(watch.grin_run(args))
        for args in ([], ["npm", "run", "render", "/grin"], ["foo", "grin", "run"], ["grin", "runner"]):
            self.assertFalse(watch.grin_run(args))

    def test_hotkey(self):
        for value in ("ctrl+alt+\xdf", "ctrl+\u212a", None):
            with self.assertRaises(ValueError):
                windows.parse_hotkey(value)
            with mock.patch.object(windows, "ON", True):
                windows.hotkey(value, None)

    @mock.patch.object(windows, "ON", True)
    @mock.patch("subprocess.CREATE_NO_WINDOW", 0, create=True)
    @mock.patch.dict(os.environ, SystemRoot=str(Path.cwd()))
    def test_toast(self):
        with mock.patch("subprocess.Popen", side_effect=ValueError) as launch:
            windows.toast("a\0b", "c\0d")
            args, kwargs = launch.call_args
            self.assertTrue(Path(args[0][0]).is_absolute())
            self.assertEqual(Path(args[0][0]).name, "powershell.exe")
            self.assertEqual(kwargs["env"]["GRIN_TITLE"], "a b")
            self.assertEqual(kwargs["env"]["GRIN_TEXT"], "c d")

    def test_resolve_empty_home(self):
        for name in ("GRIN Watch Renders.lua", "GRIN Import Markers.lua"):
            script = Path(windows.__file__).parent / "resolve" / name
            self.assertIn('if not home or home == "" then', script.read_text(encoding="utf-8"))
