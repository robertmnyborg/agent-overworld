# Try the capture hotkey

This guide sets up the quick-capture hotkey for cmux and tests it in four steps. Setup takes about 15 minutes.

## What you need

- A Mac with cmux installed by Homebrew, at `/opt/homebrew/bin/cmux`.
- Claude Code installed at `~/.local/bin/claude`.
- The Slack connector in Claude Code, if you want a capture to read a Slack thread.

If cmux or Claude Code is at a different path, change `CMUX` or `CLAUDE` near the top of `~/Projects/agent-overworld/server.py`.

## Set up

1. Clone the repo to this exact path. The startup script uses this path.

   ```sh
   git clone https://github.com/robertmnyborg/agent-overworld ~/Projects/agent-overworld
   ```

2. Add this line to the end of `~/.zshrc`:

   ```sh
   source ~/Projects/agent-overworld/autostart.zsh
   ```

3. Open a new tab in cmux. This starts the Overworld server.

   Expected result: within 15 seconds, a pinned "Overworld" workspace shows in slot 1 and a "Scratch" workspace shows in slot 2.

4. Install Hammerspoon:

   ```sh
   brew install --cask hammerspoon
   ```

5. If you already have a `~/.hammerspoon/init.lua`, make a backup copy of the file. The next step replaces the file.

   ```sh
   cp ~/.hammerspoon/init.lua ~/.hammerspoon/init.lua.bak
   ```

6. Copy the hotkey script into Hammerspoon:

   ```sh
   mkdir -p ~/.hammerspoon && cp ~/Projects/agent-overworld/hammerspoon/init.lua ~/.hammerspoon/init.lua
   ```

7. Open Hammerspoon. In System Settings > Privacy & Security > Accessibility, turn on Hammerspoon.

   Expected result: Hammerspoon runs with no menu bar icon. Test 1 confirms that the hotkey works. The hotkey needs Accessibility to copy a Slack link.

8. If Hammerspoon was already open, quit Hammerspoon and open it again so it loads the new file.

## Test

### Test 1: a plain note

1. Press ctrl+alt+cmd+N.

   Expected result: a capture box opens.

2. Type `Test capture: reply with one line that says hello`. Press Enter.

   Expected result: an alert says "Capture received", then "No work item matched: started a new tab."

3. Open the Scratch workspace in cmux.

   Expected result: a new tab named "Capture: Test capture: reply…" runs Claude Code. The session reads its brief, moves its tab to a workspace that fits, and replies.

4. Close the test tab.

### Test 2: a Slack message

1. Open Slack. Put the mouse over a message.
2. Press ctrl+alt+cmd+N.

   Expected result: the capture box opens with the link to that message.

3. Type a short note, for example `summarize this thread`. Press Enter.

   Expected result: a new tab opens in Scratch. The session reads the Slack thread, then does what the note asks.

If the box says "No Slack message under the mouse", move the mouse onto the message text and press the hotkey again.

### Test 3: the same Slack thread again

1. Put the mouse over a message in the same thread from Test 2.
2. Press ctrl+alt+cmd+N. Type a note. Press Enter.

   Expected result: the alert says "Sent to <workspace> / <tab> (same Slack thread)". No new tab opens. The note goes into the tab from Test 2.

### Test 4: a screenshot

1. Press cmd+ctrl+shift+4 and select part of the screen. This copies the screenshot to the clipboard.
2. Press ctrl+alt+cmd+N.

   Expected result: the capture box shows "Screenshot attached".

3. Type `describe this screenshot`. Press Enter.

   Expected result: a new tab opens. The session reads the screenshot and describes it.

## If something fails

- If the alert says "Overworld server is not running", open a new cmux tab. A new cmux tab starts the server again. If the alert comes back, read the last lines of `~/.overworld/server.log`.
- If no new tab opens, look at `~/.overworld/server.log`.
- If the hotkey does nothing, make sure Hammerspoon is running and has Accessibility. Then look in the Hammerspoon console for an error.

## Known limits

- The brief that each capture session reads names "Robert". The session still works for you. Change the text in `CAPTURE_RULES` in `server.py` if you want your own name.
- Test 3 works without setup: the server remembers which tab owns each Slack thread. A note with no Slack link opens a new tab each time, until you set up work items in the Overworld page.
