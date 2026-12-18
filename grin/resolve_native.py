"""Self-contained scripts for Resolve's Lua console, including hosts without io.open."""
from pathlib import Path
import secrets
import stat

from grin import cartridge, i18n, safety, store


def _quote(text):
    # Lua 5.1 takes three decimal digits per byte. Keep input out of source syntax
    # even when a note contains quotes, newlines, comment delimiters or Unicode.
    return '"' + "".join(f"\\{b:03d}" for b in text.encode("utf-8")) + '"'


def _row(note):
    if not isinstance(note, dict):
        raise ValueError(i18n.t("dr_invalid"))
    seconds, text = note.get("t"), note.get("text")
    if not store.finite(seconds) or not 0 <= seconds <= 1e6:
        raise ValueError(i18n.t("dr_invalid"))
    if not isinstance(text, str) or len(text) > 1000 or not safety.plain(text):
        raise ValueError(i18n.t("dr_invalid"))
    return "  {%s, %s}," % (seconds, _quote(safety.plain(text)))


def export(folder: Path, notes: list[dict]) -> Path:
    """Create a new preview script in an existing local review directory."""
    folder = cartridge.local(str(folder))
    if ".." in folder.parts:
        raise ValueError(i18n.t("dr_invalid"))
    for path in (*reversed(folder.parents), folder):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(i18n.t("dr_invalid"))
    if not isinstance(notes, list) or not 1 <= len(notes) <= 5000:
        raise ValueError(i18n.t("dr_invalid"))
    rows = "\n".join(_row(n) for n in notes)
    tag = "GRIN_" + secrets.token_hex(5)
    strings = ("open", "changed", "preview", "confirm", "seek", "unavailable", "result")
    labels = "\n".join(f"  {k} = {_quote(i18n.t('dr_' + k))}," for k in strings)
    script = _SCRIPT.replace("@tag@", tag).replace("@labels@", labels).replace("@rows@", rows)
    output = folder / (tag + ".lua")
    with output.open("x", encoding="ascii", newline="\n") as f:
        # Some Console versions submit each pasted line separately.
        f.write(" ".join(line.strip() for line in script.splitlines() if line.strip()))
    return output


_SCRIPT = """do
@tag@ = nil
local msg = {
@labels@
}
local notes = {
@rows@
}
local function context()
  local app = resolve or (Resolve and Resolve())
  local manager = app and app:GetProjectManager()
  local project = manager and manager:GetCurrentProject()
  local tl = project and project:GetCurrentTimeline()
  if not tl then return end
  local raw = tostring(tl:GetSetting("timelineFrameRate")):gsub(",", ".")
  local fps = tonumber(raw:match("^%s*(%d+%.?%d*)"))
  local first, last = tl:GetStartFrame(), tl:GetEndFrame()
  local pid, tid = project:GetUniqueId(), tl:GetUniqueId()
  if not fps or fps < 1 or fps > 240 or not first or not last or last <= first
     or not pid or pid == "" or not tid or tid == "" then return end
  for _, base in ipairs({24, 30, 48, 60, 120}) do
    local exact = base * 1000 / 1001
    if math.abs(fps - exact) < 0.01 then fps = exact end
  end
  local tc = tl:GetStartTimecode()
  if not tc then return end
  return {tl=tl, project=project:GetName(), name=tl:GetName(), pid=pid, tid=tid,
          first=first, size=last-first, fps=fps, tc=tc}
end

local target = context()
if not target then print(msg.open) return end
local function current()
  local c = context()
  if c and c.pid == target.pid and c.tid == target.tid and c.first == target.first
     and c.size == target.size and c.fps == target.fps and c.tc == target.tc then return c.tl end
  print(msg.changed)
end

local function timecode(offset)
  local h,m,s,sep,f = target.tc:match("^(%d+):(%d+):(%d+)([:;])(%d+)$")
  if not h then return end
  local base = math.floor(target.fps + 0.5)
  local minutes = h*60 + m
  local n = (minutes*60 + s)*base + tonumber(f) + offset
  if sep == ";" then
    if (base ~= 30 and base ~= 60) or target.fps == base then return end
    local drop = base / 15
    n = n - drop * (minutes - math.floor(minutes/10))
    local ten = base*600 - drop*9
    local extra = math.max(0, math.floor((n%ten - drop)/(base*60 - drop)))
    n = n + drop * (9*math.floor(n/ten) + extra)
  end
  local sec = math.floor(n/base)
  return string.format("%02d:%02d:%02d%s%02d", math.floor(sec/3600)%24,
                       math.floor(sec/60)%60, sec%60, sep, n%base)
end

local frames, groups, outside = {}, {}, 0
for _, row in ipairs(notes) do
  local at = math.floor(row[1]*target.fps + 0.5)
  if at >= target.size then
    outside = outside + 1
  else
    if not groups[at] then
      groups[at] = {}
      frames[#frames+1] = at
    end
    table.insert(groups[at], row[2])
  end
end
table.sort(frames)
local function scan(tl)
  local markers = tl:GetMarkers()
  if type(markers) ~= "table" then print(msg.changed) return end
  local ready, duplicates, conflicts = {}, 0, 0
  for _, at in ipairs(frames) do
    local found = markers[at] or markers[tostring(at)]
    local text = table.concat(groups[at], " / ")
    if not found then
      ready[#ready+1] = {at, text}
    elseif found.note == text then
      duplicates = duplicates + 1
    else
      conflicts = conflicts + 1
    end
  end
  print(string.format(msg.preview, #ready, duplicates, conflicts, outside))
  return ready
end

print("GRIN", target.project, target.name, target.tc, target.fps)
local ready = scan(target.tl)
if not ready then return end
for i, at in ipairs(frames) do
  print(i, timecode(at) or at, table.concat(groups[at], " / "))
end
local function seek(i)
  local tl = current()
  local tc = frames[i] and timecode(frames[i])
  if tl and (not tc or not tl:SetCurrentTimecode(tc)) then print(msg.unavailable) end
end
local function apply()
  local tl = current()
  if not tl then return end
  local now = scan(tl)
  if not now or #now ~= #ready then print(msg.changed) return end
  for i, row in ipairs(now) do
    if row[1] ~= ready[i][1] then print(msg.changed) return end
  end
  local added = 0
  for _, row in ipairs(now) do
    if tl:AddMarker(row[1], "Yellow", "GRIN", row[2], 1, "") then added = added + 1 end
  end
  print(string.format(msg.result, added, #now-added))
end
@tag@ = {seek=seek, apply=apply}
if #frames > 0 then print(msg.seek, "@tag@.seek(1)") end
if #ready > 0 then print(msg.confirm, "@tag@.apply()") end
end
"""
