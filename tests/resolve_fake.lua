-- Runs the two Resolve scripts against a fake Resolve. Usage: fuscript -l lua tests/resolve_fake.lua
-- Needs GRIN_HOME pointing to an empty folder with a "progress" folder inside.
local home = assert(os.getenv("GRIN_HOME"))
local function read(p) local f = io.open(p, "rb"); if not f then return nil end local s = f:read("*a"); f:close(); return s end
local here = (arg and arg[0] or "tests/resolve_fake.lua"):gsub("[^/\\]*$", "")
local scripts = os.getenv("GRIN_SCRIPTS") or (here .. "../grin/resolve/")

local env = setmetatable({}, { __index = getfenv() })
local function play(name) setfenv(assert(loadfile(scripts .. name)), env)() end

-- Resolve Free 21.1.1 has no Lua file I/O.
env.io = false
play("GRIN Import Markers.lua")
play("GRIN Watch Renders.lua")
env.io = nil

local steps = { { JobStatus = "Ready" }, { JobStatus = "Rendering", CompletionPercentage = 40, EstimatedTimeRemainingInMs = 61500 },
  { JobStatus = "Complete", CompletionPercentage = 100, TimeTakenToRenderInMs = 9000 } }
local at, log = 0, {}
local project = { GetRenderJobList = function() return { { JobId = "ab-1", OutputFilename = 'Cut "v4".mov' }, { JobId = "old" } } end,
  GetRenderJobStatus = function(_, id) return id == "old" and { JobStatus = "Complete", CompletionPercentage = 100 } or steps[math.min(at + 1, 3)] end }
local added = {}
local timeline = { GetSetting = function() return "23.976" end, GetMarkers = function() return added end,
  AddMarker = function(_, f, color, name, note, d) added[f] = { note = note }; return true end }
project.GetCurrentTimeline = function() return timeline end
env.resolve = { GetProjectManager = function() return { GetCurrentProject = function() return project end } end }
env.bmd = { wait = function()
  log[#log + 1] = read(home .. "/progress/resolve-ab-1.json") or "none"
  at = at + 1
  if at == 4 then local f = io.open(home .. "/resolve-watch.txt", "wb"); f:write("newer"); f:close() end
end }
play("GRIN Watch Renders.lua")
assert(log[1] == "none")
assert(log[2]:find('"name":"Cut \\"v4\\".mov","pct":40', 1, true) and log[2]:find('"eta":61', 1, true), log[2])
assert(log[3]:find('"state":"ok"', 1, true), log[3])
assert(not read(home .. "/progress/resolve-old.json"), "an old job must stay quiet")

local f = io.open(home .. "/latest-markers.tsv", "wb")
f:write("1001.0000\tc\195\169u\n1001.0000\tsecond\n"); f:close()
for _ = 1, 2 do play("GRIN Import Markers.lua") end
assert(added[24000].note == "c\195\169u" and added[24001].note == "second" and not added[24002])
print("RESOLVE SCRIPTS OK")
