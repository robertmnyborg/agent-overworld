-- What the ask box may attach. Runs inside Hammerspoon with stubbed windows; returns "ok" or the first failure.
-- ask.look() must attach nothing for a password field, a password app, a private window, a bank page or an unreadable browser.
local real = {ax = hs.axuielement.applicationElement, secure = hs.eventtap.isSecureInputEnabled}
local function look(o)
  hs.eventtap.isSecureInputEnabled = function() return o.secure or false end
  local function el(t) return {attributeValue = function(_, k) return t[k] end, setTimeout = function() end, asHSWindow = function() return {id = function() return 7 end} end} end
  hs.axuielement.applicationElement = function()
    return el({AXFocusedWindow = not o.nowin and el({AXTitle = o.title, AXDocument = o.url}) or nil,
      AXFocusedUIElement = el({AXSelectedText = o.sel, AXSubrole = o.sub})})
  end
  return ask.look({name = function() return "App" end, bundleID = function() return o.id end})
end
local CH = "com.google.Chrome"
local private = {
  {id = "com.apple.Notes", title = "a", secure = true}, {id = "com.1password.1password", title = "a"}, {id = "com.apple.Passwords", title = "a"},
  {id = "org.mozilla.firefox", title = "a"}, {id = "com.apple.Safari", title = "a"}, {id = CH, title = "x - Google Chrome (Incognito)", url = "https://a.com"},
  {id = CH, title = "x - Google Chrome (Guest)", url = "https://a.com"}, {id = CH, title = "x"}, {id = CH, title = "x", url = "https://secure.chase.com/a"},
  {id = CH, title = "x", url = "https://www.firstbankofohio.com/"}, {id = CH, title = "x", url = "https://u@my.1password.com:443/"},
  {id = CH, title = "x", url = "view-source:https://secure.chase.com/a"}, {id = CH, title = "x", url = "https://chase.com./"},
  {id = CH, title = "x", url = "chrome://password-manager/passwords"}, {id = "com.apple.Notes", nowin = true}}
local open = {{id = CH, title = "x", url = "https://purchase.com/", sel = "hi"}, {id = CH, title = "x", url = "https://a.com/?next=chase.com"},
  {id = CH, title = "x", url = "https://notciti.com"}, {id = "com.apple.Notes", title = "n"}}
local ok, err = pcall(function()
  for i, o in ipairs(private) do
    local c = look(o)
    assert(c.blocked and not (c.url and c.url ~= "" and c.win) and not c.win and not c.sel and not c.title, "private case " .. i .. " attached something")
  end
  for i, o in ipairs(open) do local c = look(o); assert(not c.blocked and c.win == 7 and c.sel == o.sel, "open case " .. i .. " was blocked: " .. tostring(c.blocked)) end
  assert(look({id = "com.apple.Notes", title = "n", sel = "secret", sub = "AXSecureTextField"}).sel == nil, "secure field text was read")
end)
hs.axuielement.applicationElement, hs.eventtap.isSecureInputEnabled = real.ax, real.secure
return ok and "ok" or tostring(err)
