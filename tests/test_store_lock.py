"""Two processes rewriting the same file must not lose each other's changes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

WRITER = textwrap.dedent("""
    import sys
    from grin import store
    for i in range(40):
        with store.locked(store.home() / "count.json"):
            d = store.read(store.home() / "count.json")
            d[sys.argv[1]] = d.get(sys.argv[1], 0) + 1
            d["total"] = d.get("total", 0) + 1
            store.write(store.home() / "count.json", d)
""")


class Lock(unittest.TestCase):
    def test_no_lost_updates(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, GRIN_HOME=home, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
            procs = [subprocess.Popen([sys.executable, "-c", WRITER, name], env=env) for name in ("a", "b", "c")]
            self.assertEqual([p.wait(60) for p in procs], [0, 0, 0])
            from grin import store
            d = store.read(Path(home) / "count.json")
            self.assertEqual((d["a"], d["b"], d["c"], d["total"]), (40, 40, 40, 120))

    def test_lock_of_a_dead_process_is_released(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, GRIN_HOME=home, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
            hold = "import os, sys; from grin import store\nwith store.locked(store.home() / 'x.json'):\n    os._exit(0)"
            self.assertEqual(subprocess.run([sys.executable, "-c", hold], env=env, timeout=60).returncode, 0)
            with mock.patch.dict(os.environ, GRIN_HOME=home):
                from grin import store
                with store.locked(Path(home) / "x.json", wait=1):
                    pass

    def test_busy_after_wait(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, GRIN_HOME=home, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
            hold = ("import sys, time; from grin import store\nwith store.locked(store.home() / 'x.json'):\n"
                    "    print('in', flush=True); time.sleep(5)")
            with subprocess.Popen([sys.executable, "-c", hold], env=env, stdout=subprocess.PIPE, text=True) as p:
                try:
                    self.assertEqual(p.stdout.readline().strip(), "in")
                    with mock.patch.dict(os.environ, GRIN_HOME=home):
                        from grin import store
                        with self.assertRaises(store.Busy):
                            with store.locked(Path(home) / "x.json", wait=0.3):
                                pass
                finally:
                    p.kill()

if __name__ == "__main__":
    unittest.main()
