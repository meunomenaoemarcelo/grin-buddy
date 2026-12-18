"""Resolve review window. Never installs into the real Resolve folder: target() always points to a temp dir.

GRIN_TEST_FUSCRIPT (Resolve's fuscript) or a lua on PATH runs the window against a fake UIManager."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import types
import unittest
from unittest import mock

from grin import i18n, panel_resolve, safety, store

INJECTION = 'ação "]]; error(123); --\n🐸'
REVIEW = dict(video_name="cut <b>1</b>.mp4", created="2026-12-18T10:00:00-03:00", fps=24,
              notes=[{"t": 2.5, "text": "x"}, {"t": 2.51, "text": "y"}, {"t": 0, "text": INJECTION},
                     {"t": 1, "text": "occupied"}, {"t": 3, "text": "existing"}, {"t": 10, "text": "outside"}])
BANNED = re.compile(r"\b(loadstring|load|dofile|loadfile|require|setfenv|getfenv|rawequal)\s*[(\"']"
                    r"|\b(io|os|debug|package)\s*[.:\[]")


def tokens(lua):
    """Lua tokens without comments and string contents, enough to check block balance."""
    for m in re.finditer(r'--[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|\w+|\S', lua):
        if not m[0].startswith(("--", '"', "'")):
            yield m[0]


def decode(text):
    """What the Lua parser reads from payload(): header fields and (seconds, text) rows."""
    lines = text.splitlines()
    head = lines[0].split("\t")
    info = dict(fps=head[1], name=bytes.fromhex(head[2]).decode(), made=bytes.fromhex(head[3]).decode())
    rows = [(float(a), bytes.fromhex(b).decode()) for a, b in (line.split("\t") for line in lines[1:])]
    return head[0], info, rows


class PanelResolve(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name).resolve()
        env = mock.patch.dict(os.environ, GRIN_HOME=str(self.dir / "home"))
        env.start()
        self.addCleanup(env.stop)
        store.configure(language="en")
        self.fusion = self.dir / "Fusion"
        self.fusion.mkdir()
        where = mock.patch.object(panel_resolve, "target", lambda: self.fusion)
        where.start()
        self.addCleanup(where.stop)
        latest = mock.patch("grin.review.latest", lambda: None)
        latest.start()
        self.addCleanup(latest.stop)

    def utility(self):
        return self.fusion / "Scripts" / "Utility"

    # ---- install
    def test_install_creates_one_new_ascii_script(self):
        path = panel_resolve.install()
        self.assertIsInstance(path, Path)
        self.assertEqual(path, self.utility() / "GRIN Review.lua")
        self.assertEqual([p.name for p in self.utility().iterdir()], ["GRIN Review.lua"])
        text = path.read_bytes().decode("ascii")
        self.assertNotIn("@labels@", text)
        self.assertNotIn("@payload@", text)
        self.assertIn('local initial = ""', text)
        self.assertNotIn("\r", text)

    def test_never_replaces(self):
        first = panel_resolve.install()
        before = first.read_bytes()
        with self.assertRaises(ValueError) as caught:
            panel_resolve.install()
        self.assertIn("Nothing was replaced", str(caught.exception))
        self.assertEqual(first.read_bytes(), before)
        legacy = self.utility() / "GRIN Import Markers.lua"
        legacy.write_text("-- legacy", encoding="utf-8")
        first.unlink()
        panel_resolve.install()
        self.assertEqual(legacy.read_text(encoding="utf-8"), "-- legacy")

    def test_missing_resolve_creates_nothing(self):
        self.fusion.rmdir()
        with self.assertRaises(ValueError):
            panel_resolve.install()
        self.assertFalse(self.fusion.exists())

    def test_refuses_files_links_and_relative_paths(self):
        (self.fusion / "Scripts").write_text("not a folder", encoding="utf-8")
        with self.assertRaises(ValueError):
            panel_resolve.install()
        (self.fusion / "Scripts").unlink()
        for bad in (Path("Fusion"), self.dir / "x" / ".." / "Fusion"):
            with mock.patch.object(panel_resolve, "target", lambda bad=bad: bad):
                with self.assertRaises(ValueError):
                    panel_resolve.install()
        outside = self.dir / "outside"
        outside.mkdir()
        try:
            (self.fusion / "Scripts").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("Creating symlinks needs Developer Mode or admin rights on Windows")
        with self.assertRaises(ValueError):
            panel_resolve.install()
        self.assertEqual(list(outside.iterdir()), [])

    def test_network_folder_refused(self):
        with mock.patch.object(panel_resolve, "target", lambda: Path("//server/share/Fusion")), \
                mock.patch.object(safety, "network_path", lambda value: True):
            with self.assertRaises(ValueError):
                panel_resolve.install()

    def test_target_per_platform(self):
        windows = types.SimpleNamespace(platform="win32")
        with mock.patch.object(panel_resolve, "sys", windows), mock.patch.dict(os.environ, APPDATA=str(self.dir)):
            self.assertEqual(TARGET(), self.dir / "Blackmagic Design/DaVinci Resolve/Support/Fusion")
        with mock.patch.object(panel_resolve, "sys", windows), mock.patch.dict(os.environ):
            os.environ.pop("APPDATA", None)
            with self.assertRaises(ValueError):
                TARGET()
        for platform, tail in (("darwin", "Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion"),
                               ("linux", ".local/share/DaVinciResolve/Fusion")):
            with mock.patch.object(panel_resolve, "sys", types.SimpleNamespace(platform=platform)):
                self.assertEqual(TARGET(), Path.home() / tail)

    def test_embeds_latest_review(self):
        with mock.patch("grin.review.latest", lambda: REVIEW):
            text = panel_resolve.install().read_text("ascii")
        expected = panel_resolve._quote(panel_resolve.payload(REVIEW))
        self.assertIn("local initial = " + expected, text)
        self.assertNotIn("error(123)", text)

    def test_broken_review_still_installs_empty_window(self):
        with mock.patch("grin.review.latest", lambda: dict(REVIEW, notes=[{"t": -1, "text": "x"}])):
            text = panel_resolve.install().read_text("ascii")
        self.assertIn('local initial = ""', text)

    # ---- generated Lua
    def test_lua_reads_no_files_and_runs_no_text(self):
        text = panel_resolve.script(panel_resolve.payload(REVIEW))
        self.assertIsNone(BANNED.search(text), BANNED.search(text))
        self.assertNotIn("error(123)", text)
        text.encode("ascii")

    def test_lua_blocks_balance(self):
        words = list(tokens(panel_resolve.script(panel_resolve.payload(REVIEW))))
        openers = sum(words.count(k) for k in ("function", "if", "do"))
        self.assertEqual(openers, words.count("end"))
        self.assertEqual(words.count("repeat"), words.count("until"))
        for a, b in ("()", "{}", "[]"):
            self.assertEqual(words.count(a), words.count(b), a + b)

    def test_every_label_in_both_languages(self):
        source = panel_resolve.SOURCE.read_text("ascii")
        used = set(re.findall(r"\bmsg\.(\w+)", source))
        self.assertEqual(used, set(panel_resolve.LABELS))
        for key in [*("drp_" + k for k in panel_resolve.LABELS),
                    "drp_path", "drp_missing", "drp_exists", "drp_invalid", "drp_no_review"]:
            en, pt = i18n.WORDS[key]
            self.assertTrue(en.strip() and pt.strip(), key)
            self.assertEqual(re.findall(r"%[ds]", en), re.findall(r"%[ds]", pt), key)
        for lang in i18n.LANGUAGES:
            store.configure(language=lang)
            text = panel_resolve.script()
            self.assertIn(panel_resolve._quote(i18n.t("drp_confirm")), text)

    # ---- paste payload
    def test_payload_round_trip(self):
        text = panel_resolve.payload(REVIEW)
        self.assertTrue(text.isascii())
        self.assertNotIn("error", text)
        header, info, rows = decode(text)
        self.assertEqual(header, "GRIN-RESOLVE 1")
        self.assertEqual(info, dict(fps="24", name="cut <b>1</b>.mp4", made="2026-12-18T10:00:00-03:00"))
        self.assertEqual(rows[0], (0.0, safety.plain(INJECTION)))
        self.assertEqual([t for t, _ in rows], sorted(t for t, _ in rows))
        self.assertEqual(len(rows), len(REVIEW["notes"]))
        for line in text.splitlines()[1:]:
            self.assertRegex(line, r"^\d+\.\d{4}\t[0-9a-f]+$")

    def test_payload_uses_latest_review(self):
        with mock.patch("grin.review.latest", lambda: REVIEW):
            self.assertEqual(panel_resolve.payload(), panel_resolve.payload(REVIEW))
        with self.assertRaises(ValueError):
            panel_resolve.payload()

    def test_payload_rejects_bad_notes(self):
        for notes in ([], None, [None], [{"t": 1}], [{"t": 0, "text": "  "}], [{"t": 0, "text": "x" * 1001}],
                      *([{"t": t, "text": "n"}] for t in (-1, float("nan"), float("inf"), 1e9, "1", False, None))):
            with self.assertRaises(ValueError, msg=repr(notes)):
                panel_resolve.payload(dict(REVIEW, notes=notes))
        odd = panel_resolve.payload(dict(REVIEW, fps=float("nan"), video_name=7, created=None))
        self.assertEqual(odd.splitlines()[0], "GRIN-RESOLVE 1\t\t\t")

    # ---- optional run in a Lua host
    def lua(self):
        fs, lua = os.environ.get("GRIN_TEST_FUSCRIPT"), safety.find_program("lua")
        if not (fs or lua):
            self.skipTest("Set GRIN_TEST_FUSCRIPT or install a Lua interpreter")
        return [fs, "-l", "lua"] if fs else [lua]

    def run_lua(self, harness):
        cmd = self.lua()
        path = self.dir / "harness.lua"
        path.write_text(harness, encoding="utf-8")
        result = subprocess.run([*cmd, path.name], cwd=self.dir, capture_output=True, timeout=15)
        self.assertIn(b"PASSED", result.stdout, result.stdout + result.stderr)
        self.assertEqual(result.returncode, 0)

    def test_window_with_fake_ui(self):
        script = panel_resolve.script(panel_resolve.payload(REVIEW))
        injection = panel_resolve._quote(safety.plain(INJECTION))
        self.run_lua(_UI.replace("@script@", script).replace("@injection@", injection))

    def test_no_window_falls_back(self):
        script = panel_resolve.script(panel_resolve.payload(REVIEW))
        fallback = panel_resolve._quote("GRIN: " + i18n.t("drp_no_window"))
        self.run_lua(_NO_UI.replace("@script@", script).replace("@fallback@", fallback))


TARGET = panel_resolve.target


_TIMELINE = r'''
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
local printed = {}
local print = function(...) printed[#printed+1] = table.concat({...}, " ") end
'''

_UI = _TIMELINE + r'''
local items, closed, drive = {}, false, nil
local ui = {}
for _, kind in ipairs({"VGroup", "HGroup", "Label", "TextEdit", "Button", "LineEdit", "Tree"}) do
  ui[kind] = function(self, spec)
    assert(self == ui)
    spec.kind = kind
    if spec.ID then items[spec.ID] = spec end
    return spec
  end
end
local win = {On=setmetatable({}, {__index=function(t, k) local v = {} rawset(t, k, v) return v end})}
function win:GetItems() return items end
function win:Show() end
function win:Hide() end
local disp = {}
function disp:AddWindow(spec)
  assert(spec.ID == "GRINReview")
  local tree = items.Notes
  tree.rows = {}
  function tree:Clear() self.rows = {} end
  function tree:NewItem() return {Text={}} end
  function tree:AddTopLevelItem(row) self.rows[#self.rows+1] = row end
  function tree:SetHeaderLabels(h) self.header = h end
  function tree:CurrentItem() return self.current end
  return win
end
function disp:RunLoop() drive() end
function disp:ExitLoop() closed = true end
local fu = {UIManager=ui}
local bmd = {UIDispatcher=function(u) assert(u == ui) return disp end}

drive = function()
  local rows = items.Notes.rows
  assert(#rows == 4, items.Status.Text)
  assert(items.Add.Enabled and not items.Confirm.Enabled, items.Status.Text)
  assert(items.Review.Text:find("cut <b>1</b>.mp4", 1, true))
  assert(items.Target.Text:find("01:00:00:00", 1, true) and items.Target.Text:find("24 fps", 1, true))
  items.Notes.current = rows[3]
  win.On.Jump.Clicked()
  assert(pos == "01:00:02:12")
  win.On.Notes.ItemDoubleClicked({item=rows[1]})
  assert(pos == "01:00:00:00")
  win.On.Confirm.Clicked()
  assert(count == 0)
  win.On.Add.Clicked()
  assert(count == 0 and items.Confirm.Enabled and not items.Add.Enabled)
  win.On.Cancel.Clicked()
  assert(count == 0 and not items.Confirm.Enabled and items.Add.Enabled)
  win.On.Add.Clicked()
  tid = "changed"
  win.On.Confirm.Clicked()
  tid = "timeline"
  assert(count == 0 and not items.Confirm.Enabled and not items.Add.Enabled)
  win.On.Load.Clicked()
  win.On.Add.Clicked()
  markers[60] = {note="new"}
  win.On.Confirm.Clicked()
  assert(count == 0)
  markers[60] = nil
  win.On.Load.Clicked()
  win.On.Add.Clicked()
  win.On.Confirm.Clicked()
  assert(count == 2 and markers[60].note == "x / y")
  assert(markers[0].note == @injection@)
  assert(markers[24].note == "other" and markers[72].note == "existing")
  assert(not items.Add.Enabled)
  items.Paste.PlainText = "1.5\tplain tsv\nnot a note\n"
  win.On.Paste.TextChanged()
  assert(not items.Add.Enabled)
  win.On.Load.Clicked()
  assert(#items.Notes.rows == 1 and items.Notes.rows[1].Text[3] == "plain tsv")
  items.Paste.PlainText = "os.exit(1)\n0\tprint(123)\n"
  win.On.Load.Clicked()
  assert(#items.Notes.rows == 1 and items.Notes.rows[1].Text[3] == "print(123)")
  for _, line in ipairs(printed) do assert(line ~= "123") end
  items.Paste.PlainText = "GRIN-RESOLVE 1\t24\t\t\n1\tzz\n"
  win.On.Load.Clicked()
  assert(#items.Notes.rows == 0 and not items.Add.Enabled)
  fps, tc = "29.97 DF", "00:00:59;00"
  items.Paste.PlainText = "0\ta\n1\tb\n"
  win.On.Load.Clicked()
  items.Notes.current = items.Notes.rows[2]
  win.On.Jump.Clicked()
  assert(pos == "00:01:00;02", pos)
  win.On.GRINReview.Close()
  assert(closed)
end

local function script() @script@ end
script()
assert(closed)
io.write("PASSED\n")
'''

_NO_UI = _TIMELINE + r'''
local fu, bmd = nil, nil
local function script() @script@ end
script()
assert(count == 0 and #printed == 1 and printed[1] == @fallback@, printed[1])
fu = {UIManager={}}
bmd = {UIDispatcher=function() error("not in this edition") end}
script()
assert(count == 0 and #printed == 2)
io.write("PASSED\n")
'''
