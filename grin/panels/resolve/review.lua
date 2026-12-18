-- GRIN Review: preview review notes and add them as markers to the active timeline.
-- Installed by GRIN on request. Pasted text is parsed as data and never run.
local msg = {
@labels@
}
local initial = @payload@

-- Same timeline reading as the Console script that GRIN exports.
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
  return {tl=tl, project=tostring(project:GetName()), name=tostring(tl:GetName()), pid=pid, tid=tid,
          first=first, size=last-first, fps=fps, tc=tc}
end

local function timecode(target, offset)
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

-- Pasted text: "GRIN-RESOLVE 1" header and hex note lines, or latest-markers.tsv lines.
local function unhex(s)
  return (s:gsub("%x%x", function(h) return string.char(tonumber(h, 16)) end))
end

local function tidy(s)
  s = s:gsub("%c", " "):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", "")
  if #s > 1000 then s = s:sub(1, 1000):gsub("[\192-\255][\128-\191]*$", "") end
  return s
end

local function hexed(s)
  return s and #s % 2 == 0 and s:match("^%x*$") ~= nil
end

local function parse(text)
  if type(text) ~= "string" or #text > 2000000 then return nil, msg.too_long end
  local rows, info, bad = {}, nil, 0
  for line in (text .. "\n"):gmatch("([^\n]*)\n") do
    line = line:gsub("\r$", "")
    if line:match("^%s*$") then
      -- blank
    elseif not info and #rows == 0 and line:match("^GRIN%-RESOLVE 1\t") then
      local fps, name, made = line:match("^GRIN%-RESOLVE 1\t([%d.]*)\t(%x*)\t(%x*)$")
      if not hexed(name) or not hexed(made) then return nil, msg.empty end
      info = {fps=fps, name=tidy(unhex(name)), made=tidy(unhex(made))}
    else
      local t, body = line:match("^(%d+%.?%d*)\t(.+)$")
      t = tonumber(t)
      if info then body = hexed(body) and unhex(body) or nil end
      body = body and tidy(body)
      if t and t <= 1000000 and body and body ~= "" and #rows < 5000 then
        rows[#rows+1] = {t, body}
      else
        bad = bad + 1
      end
    end
  end
  if #rows == 0 then return nil, msg.empty end
  return rows, info, bad
end

local function plan(notes, target)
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
  local list = {}
  for _, at in ipairs(frames) do list[#list+1] = {at=at, text=table.concat(groups[at], " / ")} end
  return list, outside
end

-- Marks each planned note as new, same or busy. Returns the frames that would get a marker.
local function scan(tl, list)
  local markers = tl:GetMarkers()
  if type(markers) ~= "table" then return end
  local ready = {}
  for _, m in ipairs(list) do
    local found = markers[m.at] or markers[tostring(m.at)]
    if not found then
      m.state = "new"
      ready[#ready+1] = m.at
    elseif found.note == m.text then
      m.state = "same"
    else
      m.state = "busy"
    end
  end
  return ready
end

local function equal(a, b)
  if #a ~= #b then return false end
  for i = 1, #a do
    if a[i] ~= b[i] then return false end
  end
  return true
end

local ui = fu and fu.UIManager
local window_ok, disp = pcall(function() return bmd.UIDispatcher(ui) end)
if not ui or not window_ok or not disp then
  print("GRIN: " .. msg.no_window)
else
  do
    local win = disp:AddWindow({ID="GRINReview", WindowTitle=msg.title, Geometry={120, 120, 760, 640},
      ui:VGroup{
        ui:Label{Text=msg.hint, WordWrap=true, Weight=0},
        ui:TextEdit{ID="Paste", Weight=1, Events={TextChanged=true}},
        ui:HGroup{Weight=0, ui:Button{ID="Load", Text=msg.load}},
        ui:LineEdit{ID="Review", ReadOnly=true, Weight=0},
        ui:LineEdit{ID="Target", ReadOnly=true, Weight=0},
        ui:Tree{ID="Notes", Weight=3, Events={ItemDoubleClicked=true}},
        ui:Label{ID="Status", Text="", WordWrap=true, Weight=0},
        ui:HGroup{Weight=0,
          ui:Button{ID="Jump", Text=msg.jump},
          ui:Button{ID="Add", Text=msg.add, Enabled=false},
          ui:Button{ID="Confirm", Text=msg.confirm, Enabled=false},
          ui:Button{ID="Cancel", Text=msg.cancel, Enabled=false},
          ui:Button{ID="Done", Text=msg.close},
        },
      },
    })
    local itm = win:GetItems()
    local state = {}

    local function say(text) itm.Status.Text = text end

    local function disarm()
      state.armed = nil
      itm.Confirm.Enabled = false
      itm.Cancel.Enabled = false
      itm.Add.Enabled = state.ready ~= nil and #state.ready > 0
    end

    local function forget(text)
      state.list, state.ready = nil, nil
      disarm()
      say(text)
    end

    -- The timeline bound at preview, or nil when the project, timeline, start, length or rate changed.
    local function current()
      local c, t = context(), state.target
      if c and t and c.pid == t.pid and c.tid == t.tid and c.first == t.first
         and c.size == t.size and c.fps == t.fps and c.tc == t.tc then return c.tl end
      forget(msg.changed)
    end

    local names = {new=msg.new, same=msg.same, busy=msg.busy}
    local function fill()
      itm.Notes:Clear()
      for i, m in ipairs(state.list or {}) do
        local row = itm.Notes:NewItem()
        row.Text[0] = tostring(i)
        row.Text[1] = timecode(state.target, m.at) or tostring(m.at)
        row.Text[2] = names[m.state] or ""
        row.Text[3] = m.text
        itm.Notes:AddTopLevelItem(row)
      end
    end

    local function counts()
      local n = {new=0, same=0, busy=0}
      for _, m in ipairs(state.list) do n[m.state] = n[m.state] + 1 end
      return string.format(msg.preview, n.new, n.same, n.busy, state.outside, state.bad)
    end

    local function preview()
      state.target = nil
      forget("")
      itm.Notes:Clear()
      itm.Review.Text, itm.Target.Text = "", ""
      local notes, info, bad = parse(itm.Paste.PlainText)
      if not notes then return say(info) end
      local c = context()
      if not c then return say(msg.open) end
      local list, outside = plan(notes, c)
      local ready = scan(c.tl, list)
      if not ready then return say(msg.changed) end
      state.target, state.list, state.ready, state.outside, state.bad = c, list, ready, outside, bad
      itm.Review.Text = info and string.format(msg.review, info.name, info.made) or msg.pasted
      local fps = string.format("%.3f", c.fps):gsub("0+$", ""):gsub("%.$", "")
      itm.Target.Text = string.format(msg.target, c.project, c.name, c.tc, fps)
      fill()
      disarm()
      say(counts())
    end

    local function jump(index)
      if not state.list then return say(msg.pick) end
      local tl = current()
      local m = tl and state.list and state.list[index]
      if not tl then return end
      if not m then return say(msg.pick) end
      local tc = timecode(state.target, m.at)
      if not tc or not tl:SetCurrentTimecode(tc) then say(msg.unavailable) end
    end

    win.On.Load.Clicked = function() preview() end
    win.On.Paste.TextChanged = function()
      if state.list then forget(msg.stale) end
    end
    win.On.Notes.ItemDoubleClicked = function(ev)
      jump(ev and ev.item and tonumber(ev.item.Text[0]))
    end
    win.On.Jump.Clicked = function()
      local row = itm.Notes:CurrentItem()
      jump(row and tonumber(row.Text[0]))
    end

    -- First click shows what will change. Only the second button writes.
    win.On.Add.Clicked = function()
      local tl = current()
      if not tl or not state.ready then return end
      local now = scan(tl, state.list)
      if not now or not equal(now, state.ready) then return forget(msg.changed) end
      state.armed = now
      itm.Add.Enabled = false
      itm.Confirm.Enabled = true
      itm.Cancel.Enabled = true
      say(string.format(msg.ask, #now))
    end
    win.On.Cancel.Clicked = function()
      disarm()
      say(msg.cancelled)
    end
    win.On.Confirm.Clicked = function()
      local armed = state.armed
      local tl = armed and current()
      if not tl then return end
      local now = scan(tl, state.list)
      if not now or not equal(now, armed) then return forget(msg.changed) end
      local texts, added = {}, 0
      for _, m in ipairs(state.list) do texts[m.at] = m.text end
      for _, at in ipairs(now) do
        if tl:AddMarker(at, "Yellow", "GRIN", texts[at], 1, "") then added = added + 1 end
      end
      state.ready = scan(tl, state.list) or {}
      fill()
      disarm()
      say(string.format(msg.result, added, #now - added))
    end

    local function close() disp:ExitLoop() end
    win.On.Done.Clicked = close
    win.On.GRINReview.Close = close

    itm.Notes.ColumnCount = 4
    itm.Notes:SetHeaderLabels({"#", msg.col_tc, msg.col_state, msg.col_note})
    itm.Paste.PlainText = initial
    if initial ~= "" then preview() else say(msg.hint) end
    win:Show()
    disp:RunLoop()
    win:Hide()
  end
end
