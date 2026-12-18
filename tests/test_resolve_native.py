"""No live Resolve session. GRIN_TEST_FUSCRIPT optionally points to the standalone Lua host."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from grin import resolve_native, safety


class ResolveNative(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        env = patch.dict(os.environ, GRIN_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)

    def test_new_files_and_literals(self):
        notes = [{"t": 1, "text": 'ação "]]; print(123); --\n🐸'}]
        a = resolve_native.export(self.folder, notes)
        b = resolve_native.export(self.folder, notes)
        self.assertNotEqual(a, b)
        script = a.read_text("ascii")
        self.assertEqual(len(script.splitlines()), 1)
        self.assertNotIn("print(123)", script)
        self.assertNotIn("io.open", script)
        self.assertNotIn("os.", script)
        self.assertIn(a.stem + ".apply()", script)
        self.assertIn(b.stem + ".seek(1)", b.read_text("ascii"))

    def test_rejected(self):
        for notes in ([], [None], [{"t": 1}], [{"t": 0, "text": "  "}],
                      *([{"t": t, "text": "n"}] for t in (-1, float("nan"), 1e9, "1", False))):
            with self.assertRaises(ValueError):
                resolve_native.export(self.folder, notes)
        self.assertFalse(list(self.folder.glob("*.lua")))

    def test_mock_timeline(self):
        fs = os.environ.get("GRIN_TEST_FUSCRIPT")
        lua = safety.find_program("lua")
        if not (fs or lua):
            self.skipTest("Set GRIN_TEST_FUSCRIPT or install a Lua interpreter")
        notes = [{"t": 2.5, "text": "x"}, {"t": 2.51, "text": "y"},
                 {"t": 0, "text": 'ação "]]; error(123); --\n🐸'},
                 {"t": 1, "text": "occupied"}, {"t": 3, "text": "existing"},
                 {"t": 10, "text": "outside"}]
        script = resolve_native.export(self.folder, notes)
        harness = self.folder / "mock.lua"
        harness.write_text(_MOCK.replace("@script@", script.read_text("ascii")).replace("@tag@", script.stem),
                           encoding="utf-8")
        cmd = [fs, "-l", "lua"] if fs else [lua]
        result = subprocess.run([*cmd, harness.name], cwd=self.folder, capture_output=True, timeout=15)
        self.assertIn(b"PASSED", result.stdout, result.stdout + result.stderr)
        self.assertEqual(result.returncode, 0)


_MOCK = r'''
local fps, tc, tid, pid, pos, count = "24", "01:00:00:00", "timeline", "project", nil, 0
local markers = {[24]={note="other"}, [72]={note="existing"}}
local tl = {}
function tl:GetMarkers() return markers end
function tl:GetName() return tid end
function tl:GetUniqueId() return tid end
function tl:GetSetting(k) assert(k=="timelineFrameRate") return fps end
function tl:GetStartFrame() return 86400 end
function tl:GetEndFrame() return 86640 end
function tl:GetStartTimecode() return tc end
function tl:SetCurrentTimecode(t) pos=t return true end
function tl:AddMarker(at,color,name,note,duration)
  assert(not markers[at] and at < 240 and color=="Yellow" and name=="GRIN" and duration==1)
  markers[at]={note=note}
  count=count+1
  return true
end
local project = {}
function project:GetName() return pid end
function project:GetUniqueId() return pid end
function project:GetCurrentTimeline() return tl end
local manager = {}
function manager:GetCurrentProject() return project end
local resolve={GetProjectManager=function() return manager end}
local function script() @script@ end
script()
assert(count==0)
@tag@.seek(3)
assert(pos=="01:00:02:12")
tid="changed"
@tag@.apply()
tid="timeline"
pid="changed"
@tag@.apply()
pid="project"
assert(count==0)
markers[60]={note="new"}
@tag@.apply()
assert(count==0)
markers[60]=nil
@tag@.apply()
assert(count==2 and markers[60].note=="x / y")
assert(markers[0].note=='ação "]]; error(123); -- 🐸')
assert(markers[24].note=="other" and markers[72].note=="existing")
script()
@tag@.apply()
assert(count==2)
fps,tc="29.97 DF","00:00:59;00"
script()
@tag@.seek(2)
assert(pos=="00:01:00;02")
fps,tc="23.976","01:00:00:00"
script()
@tag@.seek(3)
assert(pos=="01:00:02:12")
print("PASSED")
'''
