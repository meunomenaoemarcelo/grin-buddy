-- GRIN: adds the notes of your last review as markers. Workspace > Scripts > GRIN Import Markers.
-- Open the timeline you exported for the review first. Running it twice does not duplicate markers.
if not io or not io.open then print("GRIN: @resolve_no_read@"); return end
local home = os.getenv("GRIN_HOME")
if not home or home == "" then
  if os.getenv("LOCALAPPDATA") then home = os.getenv("LOCALAPPDATA") .. "/GRIN"
  else
    local user = os.getenv("HOME") or "."
    local mac = io.open("/System/Library/CoreServices/SystemVersion.plist")
    if mac then mac:close(); home = user .. "/Library/Application Support/GRIN"
    else home = (os.getenv("XDG_DATA_HOME") or (user .. "/.local/share")) .. "/grin" end
  end
end
local project = resolve:GetProjectManager():GetCurrentProject()
local timeline = project and project:GetCurrentTimeline()
local file = io.open(home .. "/latest-markers.tsv", "rb")
if not timeline then print("GRIN: open a timeline first.")
elseif not file then print("GRIN: save a review first.")
else
  local fps = tonumber(tostring(timeline:GetSetting("timelineFrameRate")):match("[%d.]+")) or 24
  for _, n in ipairs({ 24, 30, 48, 60, 120 }) do   -- 23.976, 29.97... exact
    if math.abs(fps - n * 1000 / 1001) < 0.01 then fps = n * 1000 / 1001 end
  end
  local taken = timeline:GetMarkers() or {}
  local added, skipped = 0, 0
  for line in file:lines() do
    local t, text = line:match("^([%d.]+)\t([^\r]*)")
    if t then
      local at = math.floor(tonumber(t) * fps + 0.5)
      while taken[at] and taken[at].note ~= text do at = at + 1 end   -- one marker per frame
      if not taken[at] and timeline:AddMarker(at, "Yellow", "GRIN", text, 1, "") then
        taken[at] = { note = text }; added = added + 1
      else skipped = skipped + 1 end
    end
  end
  file:close()
  print(string.format("GRIN: %d markers added, %d skipped.", added, skipped))
end
