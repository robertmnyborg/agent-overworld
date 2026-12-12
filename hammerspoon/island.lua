-- Agent island: a small tab under the notch showing how many agent decisions wait, and any agent that finished or runs long.
-- Click it or press ctrl+alt+cmd+I to open; Esc or a click elsewhere closes. Page: proto/notch-live.html on the Overworld server.
-- Off switch: remove the dofile line for this file in ~/.hammerspoon/init.lua and reload Hammerspoon.
local URL = "http://127.0.0.1:7717/proto/notch-live.html"
local CMUX = "com.cmuxterm.app"
local CLOSED_W, OPEN_W = 320, 640

island = {}  -- global: keeps the webview, hotkey and timers alive, and lets `hs -c` drive it in tests
local lastApp = hs.application.frontmostApplication()  -- app to give focus back to; a click on the island makes Hammerspoon frontmost first
local size = {open = false, visible = false, h = 26}
local loaded = false

local function place()
  local screen = hs.screen.primaryScreen()
  local full, usable = screen:fullFrame(), screen:frame()
  local w = size.open and OPEN_W or CLOSED_W
  -- Over a full-screen app or video only an island opened with the hotkey shows.
  local covered = not size.open and hs.spaces.spaceType(hs.spaces.activeSpaceOnScreen(screen)) == "fullscreen"
  island.view:frame({x = full.x + (full.w - w) / 2, y = usable.y, w = w, h = size.visible and not covered and size.h or 1})  -- 1 px, not hidden: macOS suspends a hidden page's timers
  island.view:alpha(covered and 0 or 1)
  island.view:show()
end

island.apps = hs.application.watcher.new(function(_, event, app)
  if event == hs.application.watcher.activated and app and app:bundleID() ~= hs.processInfo.bundleID then lastApp = app end
end):start()

-- Give the keyboard back to the app Robert was in. Does nothing if he already moved to another app or is writing a capture.
function island.giveBack()
  local front = hs.application.frontmostApplication()
  if not captureView and front and front:bundleID() == hs.processInfo.bundleID and lastApp and lastApp:isRunning() then lastApp:activate() end
end

local uc = hs.webview.usercontent.new("island")
uc:setCallback(function(msg)
  local m = msg.body
  if m.a == "size" then
    size = {open = m.open, visible = m.visible, h = m.h}
    place()
  elseif m.a == "opened" then
    hs.focus()
    hs.timer.doAfter(0.05, function()
      local win = island.view:hswindow()
      if win then win:focus() end
    end)
  elseif m.a == "closed" then
    island.giveBack()
  elseif m.a == "cmux" then
    hs.application.launchOrFocusByBundleID(CMUX)
  end
end)

island.view = hs.webview.new({x = 0, y = 0, w = CLOSED_W, h = 26}, {developerExtrasEnabled = false}, uc)
  :windowStyle({"borderless"})
  :transparent(true)
  :shadow(false)
  :allowTextEntry(true)
  :closeOnEscape(false)
  :level(hs.drawing.windowLevels.floating)
  :behaviorAsLabels({"canJoinAllSpaces", "stationary", "fullScreenAuxiliary"})
  :navigationCallback(function(action)
    if action == "didFinishNavigation" then
      loaded = true
    elseif action == "didFailProvisionalNavigation" or action == "didFailNavigation" then
      loaded = false
    end
  end)
  :windowCallback(function(action, _, focused)
    if action == "focusChange" and not focused and size.open then
      island.view:evaluateJavaScript("islandClose()")
    end
  end)
  :url(URL)
place()

-- The server starts with the first cmux tab, so after a login the page can need a few tries.
island.retry = hs.timer.doEvery(10, function() if not loaded then island.view:url(URL) end end)
island.screens = hs.screen.watcher.new(place):start()
island.spaces = hs.spaces.watcher.new(place):start()  -- entering or leaving full screen switches Space
island.hotkey = hs.hotkey.bind({"ctrl", "alt", "cmd"}, "I", function()
  if loaded then
    island.view:evaluateJavaScript("islandToggle()")
  else
    hs.alert.show("Agent island: the Overworld server is not running (open a cmux tab to start it)", 4)
  end
end)
