-- GRIN: shows Resolve's render queue in the frog. Workspace > Scripts > GRIN Watch Renders.
-- It only reads the render queue. It runs until Resolve closes or you run it again.
if not io or not io.open then print("GRIN: @resolve_no_write@"); return end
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

local function quote(s)
  s = tostring(s or ""):gsub("%c", " "):gsub("\\", "\\\\"):gsub('"', '\\"')
  return '"' .. s .. '"'
end

local function save(path, text)
  local f = io.open(path .. ".tmp", "wb")
  if not f then return false end
  f:write(text); f:close()
  os.remove(path)
  return os.rename(path .. ".tmp", path) ~= nil
end

local function read(path)
  local f = io.open(path, "rb")
  if not f then return nil end
  local s = f:read("*a"); f:close(); return s
end

-- The newest copy of this script wins: an older one sees another ticket and stops.
local ticket = home .. "/resolve-watch.txt"
math.randomseed(os.time())
local me = os.time() .. "-" .. math.random(1, 1000000)
if not save(ticket, me) then
  print("GRIN: open the frog once before running this script. Folder not found: " .. home)
  return
end
print("GRIN is watching the render queue.")

local seen = {}   -- job id -> { started, state }
while read(ticket) == me do
  local ok, err = pcall(function()
    local project = resolve:GetProjectManager():GetCurrentProject()
    if not project then return end
    for _, job in pairs(project:GetRenderJobList() or {}) do
      local id = tostring(job.JobId)
      local st = project:GetRenderJobStatus(id) or {}
      local word, pct = tostring(st.JobStatus or ""), tonumber(st.CompletionPercentage) or 0
      local left = tonumber(st.EstimatedTimeRemainingInMs) or 0
      local failure = tostring(st.Error or "")
      local state
      if failure ~= "" or word:find("Fail") then state = "error"
      elseif word:find("Cancel") then state = "cancelled"
      elseif word == "Complete" or ((tonumber(st.TimeTakenToRenderInMs) or 0) > 0 and pct >= 100) then state = "ok"
      elseif word == "Rendering" or left > 0 then state = "running" end
      local old = seen[id]
      -- Only follow jobs seen rendering, so old finished jobs in the queue stay quiet.
      if state == "running" or (old and state and old.state == "running") then
        if not old or old.state ~= "running" then old = { started = os.time() } end
        old.state = state; seen[id] = old
        local name = job.OutputFilename or job.RenderJobName or job.TimelineName or "Resolve"
        local shown = state == "cancelled" and "error" or state
        local step = state == "cancelled" and "cancelled" or failure
        local eta = (state == "running" and left > 0) and string.format("%d", math.floor(left / 1000)) or "null"
        save(home .. "/progress/resolve-" .. id:gsub("[^%w-]", "") .. ".json", string.format(
          '{"name":%s,"pct":%d,"step":%s,"state":"%s","started":%d,"updated":%d,"eta":%s,"source":"resolve"}',
          quote(name), math.floor(math.max(0, math.min(100, pct))), quote(step), shown, old.started, os.time(), eta))
      end
    end
  end)
  if not ok then print("GRIN: " .. tostring(err)); break end
  bmd.wait(2)
end
print("GRIN stopped watching.")
