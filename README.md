# Agent Overworld

A live map of every cmux workspace (region) and tab (session), with each Claude/agy session's status and a one-line recap of its last reply. It runs as a local web app inside a pinned cmux browser tab.

- `server.py`: stdlib-only Python server on `127.0.0.1:7717`. Reads the records `cmux2.py` keeps and drives cmux through its CLI.
- `proto/branches.html`: one page for every width, at `/proto/branches.html` (Mac) and `/m` (phone): folders, workspaces, sessions and their open questions, answered in place with a 5 second Undo. On the Mac a click brings the session's tab beside the map (`/api/dock`); on a phone (also when cmux's laptop button streams the page from the Mac) or in a narrow window it opens inside the page (`/api/thread`: the last 24 messages and a reply box). Sessions come from `/api/rail` (`rail.py`). A session stopped on a menu or a permission shows its screen but is answered in its own tab. `OVERWORLD_HOST` sets the bind address (default 127.0.0.1). Check: `python3 evals/test_server.py`, then `node evals/page_walk.mjs`, and `evals/cmux_webview/run.sh` for cmux's iPhone bars.
- Goal note and Close, on a session opened from that page: `/api/goal?surface=<id>` says what the session is for and whether that is done, with the reply that proves it, or what is left. A model judges it with three votes when you open the session, or ahead of time once it has been quiet for 10 minutes; notes are kept in `~/.overworld/goals.json`. Claude sessions only. Close ends the tab after 5 seconds with Undo (`/api/close-session`); the conversation stays on disk. It asks first when the session is working, waits on you or has spin-offs.
- `traffic.py`: `/api/traffic?since=<seq>`, what moves on Branches. A dot runs along a session's branch for each real event in its transcript: blue leaving = it called a tool, blue arriving = the tool answered, dark = a message (yours, its reply, or another session's). A message between sessions leaves a line with an arrow for 10 minutes. A question under a day old pulses with its branch; an older one is a still ring on a colored branch. Limits: no dots for Antigravity sessions, no line when the sender's tab is closed or cannot be told, nothing moves under reduced motion. Check: `python3 evals/test_traffic.py`.
- `cmux2.py`: rebuilds in `~/.overworld/cmux2/` the session and state records cmux 2.0 no longer writes. Needs cmux NIGHTLY (2.0).
- `cmux-compat`: translates the cmux 0.65 commands the server uses to the 2.0 CLI. `CMUX_BIN` points to another copy; `CMUX_NEXT_CLI` points to a cmux outside `/Applications/cmux NIGHTLY.app`.
- `tab_roles.py`, `tab_icons.py`, `tab_marks.py`: give each Claude or Antigravity tab a color icon left of its name: blocked, else working, else finished spin-off, else spin-off, else the model. Names carry no emojis, and an icon you picked yourself is kept. After redrawing icons (`swift tab_icons/make.swift tab_icons`), update the copied ids in `extensions/action-rail/src/marks.ts` of [cmux-agent-kit](https://github.com/robertmnyborg/cmux-agent-kit).
- `proto/list.html`: the main view at `/`. Every open ask, ranked, with the reply panel beside it. `n` next, up/down to move, `/` to find.
- `index.html`: the map at `/classic` ("Map" in the list's header). Click a session to jump to it, drag a session onto another region to move it, `+` starts a new Claude session in a region, `×` twice closes one.
- `autostart.zsh`: source it from `~/.zshrc`. It starts the server from the first cmux shell, because cmux's socket only accepts processes launched inside cmux.
- `spinoff.sh`: backs the `/spinoff` skill. It opens a child session from a handoff brief and records the parent link.
- `steps.py`: runs an approved plan. Each step opens its own tab when the steps before it finish (`steps.py -h`). The map draws waiting steps as dashed dots.

- `hammerspoon/init.lua`: copy to `~/.hammerspoon/init.lua`. ctrl+alt+cmd+N opens the quick-capture box; the note (plus any Slack link or clipboard screenshot) goes to the server, which routes it to the matching work item or opens a new session.
- PR replies: a note about reviewer feedback on one of your own PRs (from pr-autopilot or the capture box) goes to the PR Replies workspace, one tab per job. Related PRs share a tab; an unsure match opens a new one, and "Wrong? Fix it in Overworld" moves it. A tab closes once all its PRs are merged or closed, it asks nothing, and it has been quiet for 10 minutes. Notes with a Slack link follow the thread instead.
- PR tree: a job with two or more PRs lists them as a tree in its side panel (the list and the other `proto/` views, not `/classic` or `/m`), refreshed from GitHub every 2 minutes. A solid line means built on the PR above, which merges first (from the base branch). A dashed line means it came out of the PR above, read from its description, so it can be wrong. PRs by other people are left out.

Work view (default, `w` toggles to the tab map): tabs map to work items (`~/.overworld/work.json`), and items map to goals. Park an item to close its tabs with a note and next step; resume reopens the same session.

Groups: sections follow cmux's native workspace groups (the sidebar folders). Drag a workspace header onto a section to regroup it.

Folders and parking: the server keeps the folders listed in `~/.overworld/settings.json` (default: Work, Tooling, Personal), plus Parked, and recreates any that cmux deletes when its last workspace leaves. Every 10 minutes a workspace with no Claude turn in 5 days moves to Parked, and back to its folder (remembered in `~/.overworld/parked.json`) after a new turn. A Scratch tab idle 2 days becomes its own workspace in Parked. Selected workspaces, ones with an unread notification, Overworld and Scratch are never parked. Captures file into an area folder and never create folders. To set your own, write `{"folders": ["Work", "Home"], "slack_domain": "yourteam"}` to that file and restart the server. `slack_domain` makes Slack threads on a work item clickable.

Shortcuts: ⌘1 opens the Overworld (it stays pinned in slot 1). ⌘⇧1 goes back to your last tab, via this line in `~/.config/cmux/cmux.json`:

```jsonc
"shortcuts": { "bindings": { "focusHistoryBack": "cmd+shift+1", "newWorkspaceGroup": "cmd+shift+g", "groupSelectedWorkspaces": "cmd+ctrl+g" } }
```
