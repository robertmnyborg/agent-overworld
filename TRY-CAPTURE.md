# Try the capture hotkey

This guide sets up the quick-capture hotkey for cmux and tests it in four steps. Setup takes about 15 minutes.

## What you need

- A Mac with cmux 2.0 (cmux NIGHTLY) in `/Applications`.
- Claude Code installed at `~/.local/bin/claude`.
- The Slack connector in Claude Code, if you want a capture to read a Slack thread.

If cmux is at a different path, set `CMUX_NEXT_CLI` to its `cmux` binary, and change `CLI` near the top of `~/Projects/agent-overworld/cmux2.py`. If Claude Code is at a different path, change `CLAUDE` near the top of `server.py`.

## Set up

1. Clone the repo to this exact path. The startup script uses this path.

   ```sh
   git clone https://github.com/robertmnyborg/agent-overworld ~/Projects/agent-overworld
   ```

2. Before you start the server, set your own sidebar folders. Replace the names below with the areas of your work. The server adds `Parked` itself.

   ```sh
   mkdir -p ~/.overworld && echo '{"folders": ["Work", "Home"]}' > ~/.overworld/settings.json
   ```

   CAUTION: The server creates these folders in your cmux sidebar and puts the folders in this order. Every 10 minutes, the server moves a workspace with no Claude turn in 5 days into Parked. When that workspace gets a new turn, the server moves it back.

3. Add this line to the end of `~/.zshrc`:

   ```sh
   source ~/Projects/agent-overworld/autostart.zsh
   ```

4. Open a new tab in cmux. This starts the Overworld server.

   Expected result: within 15 seconds, a pinned "Overworld" workspace shows in slot 1, a "Scratch" workspace shows in slot 2, and your folders show in the sidebar.

5. Install Hammerspoon:

   ```sh
   brew install --cask hammerspoon
   ```

6. If you already have a `~/.hammerspoon/init.lua`, make a backup copy of the file. The next step replaces the file.

   ```sh
   cp ~/.hammerspoon/init.lua ~/.hammerspoon/init.lua.bak
   ```

7. Copy the hotkey script into Hammerspoon:

   ```sh
   mkdir -p ~/.hammerspoon && cp ~/Projects/agent-overworld/hammerspoon/init.lua ~/.hammerspoon/init.lua
   ```

8. Open Hammerspoon. In System Settings > Privacy & Security > Accessibility, turn on Hammerspoon. The hotkey needs Accessibility to copy a Slack link.

   Expected result: a new menu bar item shows how many agent sessions wait for you. This is the agent island. Press ctrl+alt+cmd+I to open the island panel below the notch. Press Esc to close the panel.

9. If Hammerspoon was already open, quit Hammerspoon and open it again so it loads the new file.

## Test

### Test 1: a plain note

1. Press ctrl+alt+cmd+N.

   Expected result: a capture box opens.

2. Type `Test capture: reply with one line that says hello`. Press Enter.

   Expected result: an alert says "Capture received", then "No work item matched: started a new tab."

3. Open the Scratch workspace in cmux.

   Expected result: a new tab named "Capture: Test capture: reply…" runs Claude Code. The session reads its brief, moves its tab into a workspace in one of your folders, and replies.

4. Close the test tab.

### Test 2: a Slack message

1. Open Slack. Put the mouse over a message.
2. Press ctrl+alt+cmd+N.

   Expected result: the capture box opens with a "Slack message" chip.

3. Type a short note, for example `summarize this thread`. Press Enter.

   Expected result: a new tab opens in Scratch. The session reads the Slack thread, then does what the note asks.

If the box says "No Slack message under the mouse", move the mouse onto the message text and press the hotkey again.

### Test 3: the same Slack thread again

1. Put the mouse over a message in the same thread from Test 2.
2. Press ctrl+alt+cmd+N. Type a note. Press Enter.

   Expected result: the alert says "Sent to <workspace> / <tab> (same Slack thread)". No new tab opens. The note goes into the tab from Test 2.

### Test 4: a screenshot

1. Press cmd+ctrl+shift+4 and select part of the screen. This copies the screenshot to the clipboard.
2. Press ctrl+alt+cmd+N. You can also press Cmd+V in an open capture box to add a screenshot.

   Expected result: the capture box shows a "Screenshot" chip above the note.

3. Type `describe this screenshot`. Press Enter.

   Expected result: a new tab opens. The session reads the screenshot and describes it.

## If something fails

- If the alert says "Overworld server is not running", open a new cmux tab. A new cmux tab starts the server again. If the alert comes back, read the last lines of `~/.overworld/server.log`.
- If no new tab opens, look at `~/.overworld/server.log`.
- If the hotkey does nothing, make sure Hammerspoon is running and has Accessibility. Then look in the Hammerspoon console for an error.

## Known limits

- To turn off the agent island, remove the `dofile` line for `island.lua` at the end of `~/.hammerspoon/init.lua`. Then reload Hammerspoon.
- The brief that each capture session reads names "Robert". The session still works for you. Change the text in `CAPTURE_RULES` in `server.py` if you want your own name.
- Test 3 works without setup: the server remembers which tab owns each Slack thread. A note with no Slack link opens a new tab each time, until you set up work items in the Overworld page.
