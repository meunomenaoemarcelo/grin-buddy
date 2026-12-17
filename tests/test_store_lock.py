"""Two processes rewriting the same file must not lose each other's changes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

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
            self.assertFalse((Path(home) / "count.json.lock").exists())

    def test_stale_lock_is_taken_over(self):
        with tempfile.TemporaryDirectory() as home:
            os.environ["GRIN_HOME"] = home
            try:
                from grin import store
                lock = Path(home) / "x.json.lock"
                lock.write_text("")
                os.utime(lock, (1, 1))
                with store.locked(Path(home) / "x.json"):
                    pass
                self.assertFalse(lock.exists())
            finally:
                del os.environ["GRIN_HOME"]


if __name__ == "__main__":
    unittest.main()
