-- Observe the first file each script opens without touching the user's files.
local env = setmetatable({}, { __index = _G })
env.os = setmetatable({}, { __index = os })
env.os.getenv = function(key)
  if key == "GRIN_HOME" then return "" end
  if key == "LOCALAPPDATA" then return "test-root" end
end
env.resolve = { GetProjectManager = function() return { GetCurrentProject = function() end } end }
for script, file in pairs({ ["Import Markers"] = "latest-markers.tsv", ["Watch Renders"] = "resolve-watch.txt.tmp" }) do
  local path
  env.io = { open = function(name) path = name end }
  local run = assert(loadfile("grin/resolve/GRIN " .. script .. ".lua", "t", env))
  if setfenv then setfenv(run, env) end
  run()
  assert(path == "test-root/GRIN/" .. file, tostring(path))
end
print("HOME OK")
