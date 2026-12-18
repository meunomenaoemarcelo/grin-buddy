import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from grin import progress, run, watch, windows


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
        for args in (["grin.exe", "run"], ["python", "grin.py", "run"], ["python", "-m", "grin", "run"],
                     ["python", "-u", "-m", "grin", "run"], ["python", "-X", "dev", "-m", "grin", "run"]):
            self.assertTrue(watch.grin_run(args))
        for args in ([], ["npm", "run", "render", "/grin"], ["foo", "grin", "run"], ["grin", "runner"],
                     ["python", "-c", "pass", "-m", "grin", "run"]):
            self.assertFalse(watch.grin_run(args))

    def test_ffmpeg_under_python_flags(self):
        parent = mock.Mock(pid=os.getpid())
        parent.create_time.return_value = 1
        parent.cmdline.return_value = ["python", "-u", "-X", "dev", "-m", "grin", "run"]
        child = mock.Mock(pid=123, info={"name": "ffmpeg"})
        child.parents.return_value = [parent]
        child.cmdline.return_value = ["ffmpeg", "out.mp4"]
        job = f"run-{parent.pid}"
        progress.mark(job, "encode", source="run")
        watcher = watch.Watcher()
        with mock.patch.object(watch, "psutil") as ps:
            ps.process_iter.return_value = [child]
            watcher.ffmpeg()
            self.assertEqual(watcher.processes, {})
            parent.cmdline.assert_not_called()
            parent.cmdline.return_value = ["other"]
            parent.create_time.return_value = 10**12  # reused PID
            watcher.ffmpeg()
            self.assertEqual(watcher.processes, {123: "out.mp4"})

    def test_hotkey(self):
        for value in ("ctrl+alt+\xdf", "ctrl+\u212a", None):
            with self.assertRaises(ValueError):
                windows.parse_hotkey(value)
            with mock.patch.object(windows, "ON", True):
                windows.hotkey(value, None)

    @mock.patch.object(windows, "ON", True)
    @mock.patch("subprocess.CREATE_NO_WINDOW", 0, create=True)
    def test_toast(self):
        with mock.patch.dict(os.environ, SystemRoot=str(self.root)), \
                mock.patch("subprocess.Popen", side_effect=ValueError) as launch:
            windows.toast("a\0b", "c\0d")
            args, kwargs = launch.call_args
            self.assertEqual(Path(args[0][0]), self.root / "System32/WindowsPowerShell/v1.0/powershell.exe")
            self.assertEqual(kwargs["env"]["GRIN_TITLE"], "a b")
            self.assertEqual(kwargs["env"]["GRIN_TEXT"], "c d")

    def test_resolve_empty_home(self):
        lua = next((path for name in ("lua", "lua5.4", "lua5.3", "lua5.2", "lua5.1", "luajit")
                    if (path := shutil.which(name))), None)
        fusion = Path(os.environ.get("ProgramFiles", "")) / "Blackmagic Design/DaVinci Resolve/fuscript.exe"
        if not lua and not fusion.is_file():
            self.skipTest("Lua unavailable")
        command = [lua] if lua else [str(fusion), "-l", "lua"]
        result = subprocess.run([*command, "tests/resolve_home.lua"], cwd=Path(__file__).resolve().parents[1],
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"HOME OK", result.stdout, result.stderr)
