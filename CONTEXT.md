# Agent Overworld — CONTEXT

Personal tool. Visual "overworld" of all cmux agent sessions (workspaces = regions, tabs = towns), click to drill in, keybind back. Not Peek work.

## 2026-09-22
- Ran product-thinking (self-serve lane). Build Sheet: `BUILD-SHEET.md`.
- Rejected Agentshire: OpenClaw-only plugin, no Claude Code support.
- Key finding: cmux already exposes the data (`tree --all`, `list-notifications` with Waiting/Completed per surface, `focus-pane`, `read-screen`, agent hooks incl. agy, `$CMUX_SURFACE_ID` in Claude sessions). Build = view + lineage record, no new data layer.
- Claude Code transcripts carry no session→session lineage (`parentUuid` is message-level). Lineage must be written at spawn time (`/spinoff`).
- Job priority: waiting > recap > lineage > background done > connections.
- Next: step 4, build the thin slice (tree + status + recap + click-to-focus) and run it once.

## 2026-09-22 (build, thin slice shipped)
- Works: `./overworld.sh` opens workspace "Overworld" at slot 1 (⌘1): server pane + browser pane on http://127.0.0.1:7717. Regions = workspaces, towns = terminal tabs, sorted your-turn > finished > working > idle; one-line recap; click = `cmux focus-panel` (verified).
- No Claude hook added (the approved settings.json hook was unnecessary). Data comes from cmux's own files:
  - `~/.cmuxterm/claude-hook-sessions.json` → `activeSessionsBySurface` → session (pid, cwd, transcriptPath). `antigravity-hook-sessions.json` for agy.
  - `~/.cmuxterm/events.jsonl` (+ `.1` backfill) → last `agent.hook.*` per surface = status. cmux's `agentLifecycle` goes stale (one workspace said running a day after its last Notification), so events win.
  - Recap = last assistant text from the transcript tail; agy / new sessions fall back to `cmux read-screen`.
- Lineage: `/spinoff` skill (`~/.claude/skills/spinoff/`) → `spinoff.sh` opens a sibling tab, starts `claude` on a brief in `~/.overworld/handoffs/`, appends `~/.overworld/edges.jsonl`. Verified end-to-end with a test child (closed after). Trigger predicate: explicit `/spinoff` or user phrasing; it neither gates nor routes.
- Server dies with cmux; after a cmux restart run `./overworld.sh` again.
- Babysit to 2026-09-29: log wrong statuses / missing recaps here.
- v2 ideas: cross-workspace edges drawn as "from <region>"; custom-sidebar minimap; background-job towns.

## 2026-09-22 (autostart + ⌘1 fix)
- ⌘1 bug: Overworld sat at index 1 because Harness got moved above it. Fix: the workspace is now **pinned** (pinned workspaces stay on top and can't be closed by accident).
- Autostart: `autostart.zsh`, sourced from `~/.zshrc`, starts `server.py` detached the first time a cmux shell opens (pidfile `~/.overworld/server.pid` stops duplicates). cmux restores tabs at launch, so the server comes up with cmux.
- launchd was tried and dropped: cmux's socket (`automation.socketControlMode` = `cmuxOnly`) rejects processes not launched inside cmux ("Access denied - only processes started inside cmux can connect"). A process launched from a cmux shell keeps access after it's orphaned (verified ppid=1 → PONG), which is why the zshrc route works without loosening the socket mode.
- The server rebuilds the Overworld workspace every 15s if needed (create → browser tab on :7717 → pin → move to top). Verified: closed it, back in ~28s. `overworld.sh` deleted, since the server does its job now.
- Kill switch: delete the `source ~/Projects/agent-overworld/autostart.zsh` line in `~/.zshrc`, `kill $(<~/.overworld/server.pid)`, then unpin and close the Overworld workspace.
- Log: `~/.overworld/server.log`.

## 2026-09-23 (full cmux relaunch, babysit)
- Relaunch path verified live: cmux restarted ~21:19, the zshrc autostart brought the server up (new pid, ppid 1), and Overworld came back pinned in slot 1 with its map tab. The old server logged `Socket not found` while cmux was down, as expected.
- Bug found: cmux assigns NEW surface ids on relaunch, and each restored Claude session fires only `SessionStart`. So every town read "idle, since relaunch" and the your-turn list and ages vanished (12 your-turn → 0).
- Fix in `server.py`: `last_reply` also returns the last user/assistant turn's timestamp and role. When the last hook is `SessionStart` and the last turn is the assistant's, the town reads `waiting` and `since` = that turn. Result after the fix: 17 your-turn, ages back (OOD/ID correctly shows 2026-08-24).

## 2026-09-23 (layout + session management)
- Masonry layout: each region goes into the currently shortest column (rank order still reads left to right), so short regions no longer inherit the tallest region's height. At 1480px wide the whole map fits in one screen (page height = viewport 958px).
- Drag a town onto another region → `move-surface --workspace` (`/api/move`). Renders pause mid-drag.
- `+` in a region header → new tab running `claude` (`/api/new`, `NEW_SESSION_COMMAND`). `×` on hover, click twice within 3s → `close-surface` (`/api/close`). Closing kills the process; the transcript stays resumable.
- ⌘⇧1 = cmux's native Focus Back (History menu), bound in `~/.config/cmux/cmux.json` (`shortcuts.bindings.focusHistoryBack`, backup `cmux.json.bak-*`). It replaces the ⌘[ default. The first version (page keydown + `/api/back` + a 1s `identify` focus tracker) was removed: with real keystrokes the webview never received ⌘⇧1 (no `/api/back` in the log), and Robert's press landed on Harness/Ant, not the tab he was in. Verified: from the Overworld, History > Focus Back landed on the last tab used (visualization, surface:23). Verified: create/move/close on a throwaway Claude session.
- cmux gotcha: `close-surface`/`move-surface` reject the `(UUID)` form that `new-surface` prints; pass the bare UUID. A moved surface gets a new ref (surface:29 → 30), so address surfaces by UUID only.
- 2026-09-23: Robert confirmed ⌘1 → ⌘⇧1 returns to the right tab with a physical keypress.

## 2026-09-23 (auto-name)
- ✨ Auto-name all (header), ✨ per workspace header, or the `a` key (when the page has focus) → `/api/autoname`. One headless Haiku call (`claude -p --model haiku`, settings/hooks/MCP/tools off, `--no-session-persistence`, cwd `/tmp` so `~/CLAUDE.md` stays out) with `--json-schema`. Input per tab: last 5 user prompts + last reply (changed 2026-09-29, see below). Tabs ≤3 words, workspaces ≤5, truncated in code after the call. Plain shells (no agent) are skipped; exited Claude tabs are named from their transcript.
- Test: Feedback/Notes → "Team Feedback Notes" / "Feedback Patterns", 9.9s, $0.007 (Claude Code's reported cost). Names restored after.
- Auth: no ANTHROPIC_API_KEY on this Mac; `--bare` fails ("Not logged in") because it skips keychain reads, so the call uses the stripped-settings flags instead.
- Bug fixed: cmux's `activeSessionsBySurface` dropped this live session, so its tab read "shell". `agent_sessions` now picks per surface from all session records: live pid first, then newest `updatedAt`.
- Fix (same day): Auto-name all spun, then timed out. The single 22-tab call took 73s and overran the 120s limit, and the page swallowed the error. Cause: headless Claude Code runs Haiku with extended thinking (1.6k-7.8k output tokens for ~11 names). Fix: `MAX_THINKING_TOKENS=0` plus one call per workspace in parallel. All 28 names now take 5.0s total, $0.026. The button shows "renamed N" or "failed", and failures go to the server log.
- The one-big-batch run also mismatched keys (the visualization tab came out as "Acceptance Criteria"). Per-workspace calls fixed that.
- Pre-autoname names saved in `~/.overworld/names-original.txt`.

## 2026-09-23 (groups)
- Uses cmux's native workspace groups (`cmux workspace-group`), which show as collapsible folders in the left sidebar. Created **Work** and **Personal** groups, with idempotency keys `overworld-work` / `overworld-personal`.
- cmux generates an empty anchor workspace per group (it IS the group header in the sidebar). The map hides generated anchors.
- Overworld: one section per group in sidebar order, then Ungrouped. Drag a workspace by its header onto a section → `workspace-group add` (`remove` for Ungrouped), via `/api/group`. ✎ on a section header → `workspace-group rename`. Verified: round trip one workspace → Personal → Work. ⌘1 slot unaffected (Overworld stays index 0, pinned).
- Cost: the page grew from 958px to 1164px at 1480x958, because each group runs its own masonry and Harness (10 sessions) sets the Work section's height.

## 2026-09-23 (groups side by side, split-out, folder management)
- Groups render side by side, split by a 2px divider. Columns are shared out by workspace count (e.g. New Group 1 col, Work 2, Personal 2 at 1480px).
- Scroll jump fixed: every 3s refresh rebuilt the map, the page collapsed for a moment, and the browser clamped the scroll to 0. render() now saves and restores `scrollY`. Verified: 700px held across two refreshes.
- "Places Map and Recipe Database" disappeared because Personal's generated header workspace got closed. cmux then promoted the next member to header, so that workspace became the folder row. Fixed by ungroup + recreate (`overworld-personal-2`, new generated anchor). Closing a group's header in the sidebar does this again.
- Drag a session onto a group's dashed drop zone (shown only while dragging) → `move-tab-to-new-workspace` (needs `--workspace` too, or it says "Tab not found"), then `workspace-group add`. Drag more sessions onto the new workspace as before.
- `+` on a group header → `new-workspace --group --command claude`. `+ New group` (header bar) → `workspace-group create`. `×` on a group header, clicked twice → ungroup; the workspaces move to Ungrouped. cmux's `--remove-generated-anchor` only works for anchor-only groups, so for a group with members we ungroup and then `close-workspace` the generated header.
- Native equivalents in the sidebar: right-click a folder → Rename Group…, Delete Group, Ungroup Workspaces, New Workspace in Group. ⌃⌘G = new empty group, ⌘⇧G = group the selected workspaces. Right-click a workspace → New Group from Workspace / Remove from Group.
- ⌘⇧G = new empty group, ⌃⌘G = group selected workspaces (swapped from cmux defaults in `cmux.json`). ⌘⇧G is also React Grab's default inside browser panes, including the Overworld.

## 2026-09-27 (columns by height)
- Problem: columns went to groups by workspace count, so Personal (4 small workspaces) got 3 columns and Work (2 tall workspaces, 16 sessions) got 1, forcing a scroll.
- Fix in `render()`: measure each workspace box at column width in a hidden probe, start every group at 1 column, then give each spare column to the tallest group that still has more workspaces than columns (height = simulated shortest-column masonry).
- Verified at 1700x1100 CSS px: Work 2 cols / Personal 2 cols, page 961px = viewport (no scroll). Old rule not re-measured on this data.

## 2026-09-29 (trial decision)
- Decision: KEEP. Robert: "worked". Babysit window closed.
- herdr cut same day (`brew uninstall herdr`): gutter status duplicated Overworld at single-workspace scale.
- Kept from the herdr/engineer layout: for dev-server work (Discover :4000/:3001, Studio), use a cmux split with Claude on the right, server logs bottom-left, shell top-left.
- Kavor uninstalled 2026-09-29 (app + data + prefs). Overworld is the only agent-map tool left.

## 2026-09-29 (Scratch workspace)
- Purpose: one home for one-off sessions that don't justify their own workspace yet. Once one grows into a work stream, drag it onto a group's drop zone → it becomes its own workspace in that group (existing `/api/split`).
- `server.py` `ensure_scratch()` runs with the Overworld check every 15s: creates "Scratch" if missing (with a claude tab), removes it from any group, pins it, and holds it at index 1 (⌘2). The existing Scratch was in Personal; it was pulled out and pinned on the first pass.
- Map: Scratch renders as a full-width strip above the groups, sessions side by side (grid, 320px min). No rename/auto-name/drag on its header, so its title stays "Scratch" (renaming it would make the server create a second one). Auto-name still names its tabs.
- Verified at 1700x1100: cmux order Overworld(0, pinned), Scratch(1, pinned); strip 117px tall with 2 sessions; Work/Personal still 2+2 columns. Page 977px vs 961px viewport (16px over, from the strip).

## 2026-09-29 (auto-name tracks recent turns)
- Problem: Robert: names "don't help me find the last thing that I was working on". Auto-name fed Haiku the session's `aiTitle` and FIRST user prompt, both fixed early, so drifted sessions (AEO Product Strategy) kept their opening topic.
- Fix: `server.py` `recent_prompts()` replaces `session_brief()`. Input per tab is now the last `RECENT_PROMPTS = 5` real user prompts (read from the last 2MB of the transcript, deduped, tool results and `<`-wrapped hook/command records skipped) plus the last reply. `aiTitle` and first prompt dropped. `NAME_RULES` tells the model to name the latest topic.
- Verified: autoname on AEO Product Strategy renamed 7 of 9 tabs to match their latest replies (e.g. "Discover Scoring Mechanism" → "Quality Gate Scoring", whose last reply is aeo-quality-gate PR 4; "Acceptance Criteria Writing" → "Peek Attribution Framework"). 1 call, $0.022. Server restarted (pid 19952).

## 2026-10-01 (pull a session out within its group)
- Robert wanted to drag a tab out of a workspace and drop it in the same group's blank space to make it a new workspace there. `/api/split` already did this, but only through the dashed strip at the top of each group.
- Fix in `index.html`: the whole group section now accepts a session drop and splits the session into a new workspace in that group (Ungrouped → new ungrouped workspace). Workspace boxes stop session drags from bubbling, so a drop on a workspace still moves the session and a drop on its own workspace does nothing. A lone session already in the group is refused, because splitting it would only recreate its workspace.
- Verified with synthetic drag events on a throwaway shell tab (OW-TEST): Discover → blank Work space produced a new 1-session workspace in `workspace_group:2`; own-workspace drop sent no request; lone-in-Work refused by Work, accepted by Personal. Test workspace closed after.

## 2026-10-14 (subagent lane)
- Origin: compared a "Session Board" zip (Muse-built, self-reported JSONL event log → SQLite board of agents per session). Kept only its idea, a per-session lane of agents. Its pipeline, goal hierarchy and Muse shim duplicate what cmux + Overworld already do.
- Source: `<transcript stem>/subagents/agent-<id>.jsonl` + `.meta.json` (`agentType`, `description`). cmux's `SubagentStop` events carry no agent id (`extra_fields` redacted), so they can't be used.
- Status: last assistant record `stop_reason == end_turn` with no tool_use → done (detail = final text). Otherwise running (detail = current tool + first string arg), or stopped once silent for 15 min (`STALE_AFTER`).
- Lane shows running agents, plus agents that finished in the last 30 min (`LANE_WINDOW`). Max 6 rows (`LANE_MAX`), then "+N more". Header tally adds "N subagents running". Cached per file mtime.
- Verified: a Haiku Explore agent spawned from Scratch / Session Board Overworld showed as `running · Bash: ls -la …`, then as `done · 5s` with its final text, in /api/state and in the rendered page.
- Not covered: Workflow tool runs (only the subagents they spawn appear). The town status ignores background agents, so a session can show "your turn" while its agents still run.
- 2026-10-17: Robert's call on the status gap: a session waiting on him stays "your turn" even while its background agents run. The meta line now adds "(N agents still running)" so both facts show.

## 2026-10-17 (turn timeline: "why is this taking so long")
- Robert asks this almost daily. ⏱ on any Claude session row (hover), or a click on its subagent lane, opens a right-hand drawer for the current turn (last real prompt → now). It refreshes every 3s; Esc closes it.
- Drawer contents: turn length, a breakdown (model generating / tool calls / waiting on background agents / waiting on you), the 3 slowest steps with their lane, then a swimlane with one row for the main session and one per subagent. Hover a bar for its label and duration.
- `/api/timeline?surface=<uuid>` → `timeline()` in server.py. Segments come from the transcript: model = previous record → assistant record (back-to-back slices merged), tool = tool_use → matching tool_result by id, you = reply → next real prompt, agents = reply → `<task-notification` record. Open calls run to now.
- Prompt detection skips `isMeta`, `isCompactSummary` and task notifications. A reply left open while subagents still run counts as "waiting on background agents", not "your turn".
- The axis ends at the last activity, so a multi-day your-turn tail is reported in the summary instead of drawn. Example: Labs Revenue Mission shows a 59s turn plus "your turn for 5.8d".
- Verified live: Local Harness Eval, turn 12m21, one Bash call (oracle check) took 10m01. Black Book Visibility, 3 forks drawn side by side, its main lane hatched while waiting on them (1m39).

## 2026-10-21 (auto-name reads Antigravity sessions)
- Bug: auto-name named every agy tab "Gemini Argon Agent". `agent_sessions()` kept no transcript for agy, so the namer got zero prompts, and the recap fell back to `read-screen`, whose last lines are agy's model footer ("Gemini 4 Argon").
- Fix: `agy_turns()` reads cmux's agy `transcriptPath` (`~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript_full.jsonl`). Prompts = `USER_INPUT` records (text inside `<USER_REQUEST>`), reply = last `PLANNER_RESPONSE` with text. agy sessions now carry `prompts`, `recap`, `turn_at`, `turn_role`. `NAME_RULES` covers Antigravity tabs and bans Gemini/Argon/Antigravity/Agent.
- Verified: workspace "Gemini Argon Agent" → "Cobot Corp Podcast Transcripts", tab → "YouTube Transcript Pull" (1 call, $0.0003). agy recaps on the map now show the last reply instead of the footer. Timeline (⏱) still covers Claude only.

## 2026-11-06 (message a session from the map)
- Idea taken from AIOffice (github.com/ChristianFJung/AIOffice): talk to an agent without opening its tab. Rest of AIOffice skipped: it runs its own agents outside cmux, so it can't see these sessions.
- ↩ on any agent session opens a box under the card. Enter sends, Shift+Enter = new line, Esc cancels. Renders pause while it is open (same `editing` flag as rename).
- `/api/send` → `cmux paste --submit -` (text on stdin): a bracketed paste plus Enter, so multi-line text arrives as one message. cmux errors return 502 and show in red under the box ("not sent: …") and in the server log.
- Verified on a throwaway Haiku session: a 1-line and a 2-line message, via curl and via the page. Both arrived as one message and got answers. Bad surface id → 502 "Terminal surface not found". Test tab closed.
- Found while cleaning up (not fixed): cmux's `close-surface` now refuses a tab with a running process ("confirmation_required … retry with force=true"); `--force` works. Overworld's × close (`/api/close`) passes no `--force`, so it likely fails silently on live sessions. Not tested from the page. Robert: won't fix, he only closes tabs once their tasks are finished.

## 2026-11-06 (keyboard: reply inbox, move, tick, message several)
- Keys (page must have focus; ignored while typing in a box): r = reply (highlighted card, else the first "your turn" card in map order); j/k or ↓/↑ = move highlight; Enter = open that tab; Space = tick; b = one message to every ticked session; Esc = clear highlight, ticks and the pass.
- Reply box on a "your turn" card: Enter sends and jumps to the next "your turn" card (map order, wrapping), Tab skips, Esc ends the pass. Cards answered or skipped are remembered for the pass (`sent`) because the map's status only changes once the hook fires. On any other card, Enter sends and closes.
- b opens a bar at the bottom naming the targets. Sends go out in parallel; failures are named in red and stay ticked, successes are unticked.
- Highlight and ticks are kept by session id, so they survive the 3s re-render.
- Verified in the automation Chrome with two throwaway Haiku sessions: the page saw only those two as "your turn", and sends to any other session were blocked in the page for the test. r → INBOX-A, box moved itself to the second card → INBOX-B, pass ended; j/k moved; Space ticked both; b → BROADCAST reached both (read back from each tab); Enter fired focus for the highlighted card; Esc cleared. Test tabs closed.
- Not verified: real keypresses inside cmux after ⌘1. Plain letter keys worked before (`a`), but only once the page has keyboard focus.

## 2026-11-06 (keys simplified, per Robert)
- One key per job. r is the only reply key: with cards ticked it opens the bottom bar to message all of them, otherwise the box on the highlighted card (or the first "your turn" card). b removed.
- Arrows move by screen position: the nearest card in that direction, preferring cards that line up with the current one (distance on the other axis weighted 3x). Left/right cross columns and groups. j/k removed (two ways to move would conflict).
- Verified in the automation Chrome with sends blocked: Right ×3 along the Scratch row, Down into Personal, Left across into Work, Up within a column; r with nothing ticked → box on the highlighted card; Space on 2 cards then r → bar addressed to both; Esc cleared. No sends fired.

## 2026-11-06 (show the ask; reply view)
- Problem: cards showed the first ~2 lines of the last reply, but the question or next step sits at the end, so "your turn" cards hid the thing you need to answer.
- Server: `last_reply` also returns the full reply. Sessions carry `full` (last 8,000 chars) and `ask`. `ask_of()` is text-only, no model call: links reduced to their text, URLs dropped (a URL's "?" never counts), "Sources:" paragraphs skipped; then the last question in the last 4 paragraphs, else the last next-step sentence (`ASK_CUE`: next step, only you, should I, want me to, pick, decide, …), else the closing sentences of the last prose paragraph (~120 chars).
- Checked on the 8 live "your turn" sessions: 5 show the real ask ("Which option, A, B or C?", "Should I push the branch…?", "Next step only you can take: ask Austin…"); the other 3 replies ask nothing, so their cards show the closing line. "choose" was dropped from the cues after it matched "want to choose by December".
- Page: "your turn" cards show the ask in brighter text. r / ↩ opens the reply view: the session blown up over the dimmed map, full last message scrolled to the end, reply box focused. Enter sends (+ next on your-turn), Tab skips, Esc or click outside closes. Replaces the inline box under the card.
- /api/state grew to ~110 KB per 3s poll (local only).
- Verified in the automation Chrome with sends blocked: view opened on Apollo Mobile Fix scrolled to its question, Tab moved to the next your-turn session (7 waiting), Esc closed, no sends fired.

## 2026-11-06 (reply view: rendered markdown, ask first)
- Reply view renders the message as markdown (`markdown()` + `inline()` in index.html: headings, paragraphs, lists incl. wrapped/indented items, tables, code fences, quotes, bold/italic/code/links). Builds DOM with textContent only, no innerHTML, so reply text can't inject markup. Tables scroll sideways; cells ≤28 chars don't wrap.
- The ask is pinned at the top in a callout ("Needs from you" on your-turn sessions, "Where it left off" otherwise); the message starts at the top below it. 14px text, 1.6 line height, 980px panel.
- Verified on Sequence Pilot Reps (the screenshot Robert flagged): 8-row table rendered as a table, 3 lists, no raw "|" lines, callout "Next step: confirm the two names with Tim before Monday's call with Nooks."

## 2026-11-06 (the action, worked out by Haiku)
- Robert: the view needs a clear "what is the action / decision", not where it left off. Picking text out of the reply can't state an action when the reply never says one outright, so this is a model call.
- `work_out_action(full, prompt)`: one headless Haiku call (same flags as auto-name, thinking off) with `ACTION_SCHEMA` → `{kind: decision|action|none, action, options}`. Input = the user's last prompt + the reply. Cached by sha1 of the reply in `~/.overworld/actions.json`, so each reply costs one call, once.
- `keep_actions` thread: every 20s, works out the action for every "your turn" session with none cached. `/api/action?surface=` does it on demand for other sessions when the reply view opens (shows "Working out the action…" until it lands, ~5s).
- Cards: "your turn" cards show the action (fallback: the text-picked `ask`). Reply view callout: "Your decision" + option chips / "Your action" / "Nothing needed" (grey, with a suggested next instruction).
- First run: 8 your-turn sessions, $0.0051 total, ~4s each. Examples: "Choose how Austin's roundup guidance enters the Discover sales scorecard…" with chips A/B/C; "Ask Austin to add you as an admin or billing viewer on Apollo, LeadMagic and BetterContact"; "Approve pushing fix/mobile-and-direct and opening it as a stacked PR on top of #14?". On demand: Sequence Pilot Reps → "Ask Tim to confirm Tariq Rana and Mari Kawasaki…" ($0.0007).
- Known wording slip: one "none" suggestion read "Ask me how you can contribute…" ("me" = the agent).

## 2026-11-08 (Waterfall + Agents tabs, ideas from affectUI Pro)
- Built our own versions of affectUI Pro's Trace Waterfall and Agent Tree (paid, not bought; ideas only, no code). The ⏱ drawer now has tabs: Timeline (unchanged) | Waterfall | Agents. Tab and scope are remembered in localStorage.
- Server: `/api/trace?surface=&scope=turn|session&running=0|1` → `trace()` / `_agent()` in server.py. One tree: agent → model calls (deduped by `message.id`, tokens, cost) and tool calls (input/output preview, 1,200 chars) → child agents hang under the tool call that spawned them, linked by `subagents/*.meta.json` `toolUseId` (works at any depth). Session scope returns agents only (small payload). `running` comes from the map's status, because the transcript alone misread idle sessions as running.
- Cost = list price from token counts: `PRICES` table (claude-api skill, cached 2026-10-06), cache writes 1.25x (5 min) / 2x (1 h), per-model cache-read price, Haiku 5.5 >100K tier, fast mode 2x. Unknown models (e.g. `<synthetic>`, gpt) show "no price for …". Same rates as ccusage (within 3% on a token total; the gap is 1-hour writes).
- Waterfall: idle stretches over 30s are squeezed (dashed line) so a 44h turn with 12 min of work stays readable; summary shows wall time and active time; slowest step marked; sub-agents start folded; click a tool call for input/output.
- Agents: tree of cards with status, model, duration, calls, own cost and cost with sub-agents; Whole session / This turn toggle.
- Verified on all 25 live Claude sessions (each request under 0.1s; biggest turn payload 401 KB) and in the browser on "Discover sales rep scorecard" (9 parallel Sonnet sub-agents, $19.72). Live server restarted (pid 59671).
- Not built yet: Context Map (estimate only), Agent Inbox upgrades, Handoff view.

## 2026-11-08 (Context, Handoffs, Inbox: rest of the affectUI Pro ideas)
- Drawer tabs are now Timeline | Waterfall | Agents | Context | Handoffs.
- Context (`/api/context?surface=&agent=`, `context_map()`): treemap of the latest model call's context window for the main session or any sub-agent (picker). Total is exact (input + cache read + cache write of the last call). The split is estimated: system prompt and tool definitions from the `api-request-shape` record Claude Code writes, the rest from transcript text since the last `compact_boundary` (conversation, tool calls, tool results, files by path, CLAUDE.md + memory, skills, reminders, hooks), scaled to the exact total. Images count as ~1,600 tokens, not their base64 length. Free space is the dashed tile (limit 1M; Haiku 4.5 200K).
- Handoffs (`/api/handoffs?surface=`): each `/spinoff` edge (in or out, brief text) and each sub-agent (prompt given, final report). Chips: files and links the brief names (went along), and struck-through files the parent read or edited in the 30 min before that the brief never names. Screenshots, scratchpad, /tmp and tool-results files are filtered out as noise.
- Inbox (header button or `i`): every agent session plus running background sub-agents in one list, tabs Needs you / Working / Finished / All with counts, stable title order. A row unfolds to its last 6 steps (`/api/steps`, cached 5s so the 3s redraw doesn't wipe them) and Open / Reply / Waterfall, plus the Haiku-worked-out option chips on "your turn" rows (each sends that text to the session).
- Cost caveat found: Claude Code's own `cost-state` record ran ~15% above the transcript-based total for the same session; it counts calls the transcript never records. Waterfall costs are a slight undercount.
- Verified: all endpoints on all 26 live Claude sessions (each under 0.5s); browser checks of Context (Affectui session, 357k of 1M), Handoffs (Multi Provider Loops, 3 sub-agents, 1 real file flagged) and Inbox (steps survive the redraw). Live server restarted (pid 92741).

## 2026-11-08 (weekly usage meter)
- Header shows the weekly limit like the Claude desktop app: bar, %, reset time + countdown, "on pace for N%" (straight-line projection to the reset; amber at 80%+, red "on pace to run out <day time>" at 100%+), and a sparkline of this week's readings.
- Source: `https://api.anthropic.com/api/oauth/usage` (header `anthropic-beta: oauth-2025-04-20`) with the Claude Code login token read from Keychain `Claude Code-credentials` each poll (Claude Code keeps it fresh). `keep_usage` polls every 5 min and appends to `~/.overworld/usage.jsonl`; `/api/usage` returns the latest reading + this week's history. Page refreshes every 60s.
- Endpoint gives whole percents only, and `resets_at` jitters by ~1s (23:59:59.8 vs 00:00:00.4 UTC); the page rounds it to the minute.
- Verified on a test copy (:7718): live reading 10%, resets Thu 4:00 PM PST, on pace for 23%; fake 35% → amber 82%; fake 60% → "run out Tue 3:56 PM"; server down → red message. Header is now 2 rows (key hint on its own line), 67px.

## 2026-11-08 (quick capture)
- `POST /api/capture {text}` in `server.py`. If the text has a Slack link whose thread already has a tab (`~/.overworld/threads.json`, key = channel + thread ts, so reply links and top-level links of one thread match), it pastes the note into that tab. Otherwise it opens a new Claude tab in Scratch from a brief in `~/.overworld/captures/`. The session reads the source with its connector, moves and renames its own tab (`cmux move-surface --surface $CMUX_SURFACE_ID`), then does the work.
- Global hotkey: Hammerspoon (brew cask), `~/.hammerspoon/init.lua`, ctrl+alt+cmd+N. Prefills a link from the clipboard if it changed since the last capture. Needs the server, so it fails while cmux is down (the alert says so).
- Verified: a Slack reply link started a session that read the thread and filed itself as Parrots / Morgan Regional Managers. The top-level link of the same thread continued that tab. Not yet verified: a real keypress through Hammerspoon.
- Only Slack threads continue. Gmail/Jira links always start a new tab.
- Screenshots: if the clipboard holds a new image when the hotkey fires, Hammerspoon saves it to `~/.overworld/captures/<ts>.png` and appends `Screenshot: <path>` to the note. The brief tells the session to Read it. Verified: `hs -c 'return saveClipImage()'` saved a valid PNG, and a capture with that path got a correct one-line description and filed itself. `hs.ipc` is on, so `hs -c` can test functions without a keypress.

- 2026-11-09: keypress confirmed by Robert. Hover version: with Slack in front and no new link on the clipboard, the hotkey right-clicks under the mouse, presses L (Copy link), and prefills the permalink; if nothing copied it presses Escape and opens the plain box. Needs Accessibility for Hammerspoon (first press opens the prompt). Brief now also reads the Slack channel after the message (unthreaded replies). `hs -c 'hs.reload()'` can hang the client; wrap with `perl -e 'alarm 8; exec @ARGV'`.

## 2026-11-11 (capture: never file into a group; bigger box)
- Bug: the capture brief listed cmux's generated group anchors (the Work/Personal folder headers) as workspaces, so sessions filed tabs into the group itself. The Work anchor (workspace:1000020002) was renamed "Auto-approve workflow failure logs" by one.
- Fix in `server.py`: `capture_listing()` drops anchors and lists workspaces under `## Group <name> (group ref …)` headers. Rules: never move into a group itself; use a workspace that fits, else `cmux new-workspace --group <ref> --name <name>` and move there, else stay in Scratch; never rename a workspace or group. Verified `new-workspace --group` lands in Work (throwaway created and closed). Server restarted. A real end-to-end capture under the new rules is not yet verified.
- Hammerspoon: `hs.dialog.textPrompt` (one line) replaced by a 760x360 resizable webview with a wrapping textarea. Enter sends, Shift+Enter new line, Esc cancels. Verified by opening it via `capturePrompt` (global for testing) with a long Slack URL and closing it with Cancel. Backup: `~/.hammerspoon/init.lua.bak-2026-11-11`.
- `hs -c` gotcha: returning a timer/userdata object from `hs -c` gives "_coresetup.lua:26: stack overflow"; end test commands with `return "ok"`.
- Left as is: the Personal anchor (workspace:1000020007) holds a real tab, "Room Of Me", which the map hides because anchors are hidden.

## 2026-11-11 (work items, option C; branch feat/work-items, uncommitted)
- Problem (session "Open tab sprawl across spaces"): a tab was the only home for a piece of work, so re-entry meant hunting tabs, any ping off the exact Slack thread opened a duplicate tab, and nothing could be parked (29 of 56 tabs were dead shells). Plan: `plans/work-items.md`.
- Work item = record in `~/.overworld/work.json` (title, goal, people, sources, state active/parked/done, note/next/waits_on, sessions keyed by transcript path because surface ids change on cmux relaunch, per-session meta for resume). cmux workspaces untouched; people are a field, not an item.
- Seed: `/api/work/seed`, one Sonnet call over all agent tabs → proposal reviewed on the page (rename, people, move tabs, leave out) → Accept. Real run: 25 tabs → 16 items, 16s, $0.075. The 7 per-rep Rep Help tabs became one item.
- `keep_work` (30s): tabs on no item get attached to an existing item or start one flagged "new" (Haiku). Parked item whose tab comes back flips to active.
- Park (`/api/work/park`): Haiku writes note/next/waits_on, then `close-surface --force` on its tabs. Resume: `claude --resume <session>` in the last workspace (Scratch if gone) and cwd; same transcript, so the tab rejoins its item.
- Capture: Slack thread on an item's sources → that item; else Haiku route (confident only) → paste into its live tab, or resume it with the note. No match → old new-tab flow.
- Page: Work view default (`w` toggles to the tab map). Sections Needs you / Working / Open / No live tab / Parked (on you, on others) / Not on an item / Old tabs with no session (× force-closes plain shells) / Done. Drag tab onto item = move, onto dashed zone = own item, item header onto item = merge (asks in a bar).
- Verified end to end on a throwaway Haiku tab: auto-sorted to its own new item ($0.0014), parked (4.7s, tab closed), resumed (history kept, rejoined item), capture routed to it confidently ($0.0015) and delivered. Test tab closed.
- Live server restarted on this code (pid 75659). work.json holds the 16-item proposal, not accepted: Robert reviews it.
- Not verified: drag-and-drop and merge with real mouse input; a capture that resumes a parked item through the hotkey.

## 2026-11-11 (diff review, accepted, capture routing notice)
- Seed review is now a side-by-side diff (workspaces/tabs left, items right, one colored line per tab, hover isolates, drag a tab to move it). Robert accepted 16 items.
- Captures: every hotkey note logs to `~/.overworld/captures.jsonl` with where it went and why (route call now returns a reason). Hotkey alert shows "Sent to <item>: <reason>. Wrong? Fix it in Overworld." for 7s. Work view top: "Recent captures" (24h, 6 rows), each with a "Wrong? Move to…" menu (another item or New tab). `/api/capture/redirect`: tells a wrongly continued tab to ignore the note (or closes a tab opened only for it), unlinks the Slack thread, then delivers to the new target.
- Bug found and fixed: a capture moved to a new tab got re-filed by the sorter into the item it was moved out of. `work.json` `avoid` {surface: item} makes the sorter give that tab its own item instead. Verified with throwaway tabs (OWTEST3); test tabs, items and log rows removed.
- Decided: groups should be by goal, not by who's asking; people are found through capture routing + item people. Next: sender tagging on items, then goal groups in the Work view (open question: mirror in cmux sidebar or not).

## 2026-11-11 (senders, goal groups, work map)
- Sender tagging: capture briefs and item deliveries tell the session to POST `/api/work/sender` {surface, person, ask} once it has read the source. Goes on the tab's item (`asked_by`, added to people), or waits in `pending_senders` until the sorter files the tab. Verified both paths with a throwaway tab.
- Goal groups (Overworld only, cmux sidebar untouched): `/api/work/groups` = one Sonnet call grouping items by the objective they serve. First rules gave domain groups ("Parrot Automation Tools"); tightened (few groups, a tool is never a goal, "this quarter I'm trying to <title>" test) → 4 groups: Grow Discover Sales Revenue (7), Support And Coach Sales Reps (3), Build My Agent Tooling (4), Grow AI Community Presence (2), $0.016. New items from the sorter pick a group.
- Robert: the card grid "doesn't achieve its goals"; he wants to see open sessions and what they serve, like the review diff. Work view is now a 3-column map: spaces and tabs → work items → goals, curved lines per link, hover traces the chain (tab → item → goal; goal → items → tabs). Item hover shows Park/Resume/Done; drag tab→item (move), item→goal (regroup), item→item (merge, asks). Card grid code removed.

- 2026-11-12: Work map click-to-pin (click a box keeps its chain lit; click it again, empty space or Esc clears). Arriving in the Overworld pins the tab you came from: server thread keep_came_from polls cmux tree every 1s and exposes state.came_from {id, at}; page pins and scrolls to it (Tabs view selects it).

## 2026-11-12 (captures clickable, capture box movable, send confirmation)
- Recent captures: click a row → opens its session (`/api/focus`); if its session is gone, pins and scrolls to its item. Hover lights the chain in the map (tab → item → goal), or the item when the tab isn't drawn (exited sessions are hidden). Verified in the automation Chrome with focus calls intercepted: 4 rows opened the right surfaces, hover lit the expected chains, mouse-out cleared.
- Hammerspoon box: drag the top strip to move it (JS posts deltas, Lua moves the window); position and size saved in `hs.settings` `capture.frame` and reused if still on a screen. Verified by synthetic drag (+60/+40), reopen landed at the saved spot, height stable. Backup `~/.hammerspoon/init.lua.bak-2026-11-12`.
- Confirmation: instant "Capture received, finding where it belongs…" alert on send, replaced by "✓ <where it went>" (8s) plus a macOS notification "Capture filed" that stays in Notification Center. Not yet verified with a real send.
- hs -c gotcha: after a hung `hs.reload()` every call returned "stack overflow"; quitting and relaunching Hammerspoon fixed it. Test JS passed to `evaluateJavaScript` must not redeclare the page's top-level consts (wrap in an IIFE).
- Capture box redesign (same day): a leading link becomes a chip above the note ("Slack message <channel>", × drops it); screenshot shows as a chip; system font with whole-word wrap (old `word-break:break-all` split words); corner grip resizes (custom, via the same JS→Lua channel as the header drag, min 420x200); default 600x260. Sent text = link + note, same format as before. Verified by screenshots (`screencapture -l <hswindow id>`; `screen:snapshot(frame)` grabbed the wrong area) and synthetic grip drag (600x293 → 720x373). Title bar stays light in dark mode: `webview:darkMode` and `hs.preferencesDarkMode` both left it light; reverted. `hs -c 'hs.reload()'` hangs even under perl alarm; restart the app instead.

## 2026-11-19 (Galaxy view, option A of 3)
- Robert's job: track work and see its lineage as a context graph; Borderlands-style galaxy map but flat. Options offered: A galaxy map, B subway timeline, C free-form graph. Picked A, with B's timeline as the planet view.
- Page: `g` or the Galaxy button. Goals = star systems (suns), work items = planets on orbit rings (needs-you first, dormant on the outer rings, faded), size = session count, amber beacon = needs you. Pinch/⌘-scroll zooms, drag/scroll pans, click a sun = fly into that goal, click a planet = side panel, Esc goes up, 0 fits all. Breadcrumb top left; link-kind filter + dormant toggle bottom left.
- Planet panel: status, goal, next, waits on, Open tab / Resume / Park, History (one row per session on a shared time axis: first to last turn, tick per prompt, sub-agent count, purple curve = spun off from a sibling session via a /spinoff brief), Linked items (click flies there), projects, PRs, Slack threads, files edited.
- Server: `/api/galaxy`, `/api/planet?id=`. Per-transcript facts (time span, prompt times, cwd, files edited, project folders, Slack threads from prompts, PR links in replies, handoff briefs written/read, sub-agent count) cached in `~/.overworld/facts.json` by mtime: cold 2.5s for 112 transcripts / 544 MB, warm instant.
- Links are inferred, nothing new recorded: spinoff (item A wrote the brief a session of item B was started on; works across cmux relaunches, unlike edges.jsonl surface ids), same Slack thread, same files (ignoring files on >6 items), same project folder, same person (first name). Project and person links show only on hover (212 project links would be a tangle).
- Dormant = derived, never written: active item, no live tab working or waiting, no transcript activity for 5 days (`DORMANT_DAYS`). First run: 81 items, 26 dormant, 9 need you.
- Findings: no two items share an edited file (0 file links), only 3 spinoff and 2 thread links; 45 of 81 items have no goal (sorter goal-pick isn't covering new items). "Sort into goals" button on the map reruns `propose_groups` (Sonnet, ~2 cents) and replaces current goals; not run, Robert's call.
- Verified in the automation Chrome with POSTs stubbed: galaxy renders, planet click opens the panel and flies to the item, linked items list the 2 cross-item spinoffs. Live server restarted (pid 31773). Not committed.
- Not verified: real trackpad pinch/pan, Open tab / Resume / Park from the panel (stubbed).

## 2026-11-19 (galaxy is the default)
- Robert: "galaxy map isn't working". Cause: his cmux Overworld tab never reloaded, so it was still running the old page (no galaxy code). Fix: `/api/state` returns the page's mtime (`page`), and the page reloads itself when it changes. Verified: an index.html edit reached his tab within one tick.
- The galaxy now opens on every load (the stored view is ignored); `w` and `g` still switch views for the current visit.
- cmux's browser is WebKit: pinch zoom comes through gesture events, now handled alongside ctrl+wheel.
- Arriving in the Overworld from a tab opens that tab's item in the galaxy.
- Goals re-sorted at Robert's request ($0.08, 18s): Equip Sales Reps To Win 31, Build My Agent Tooling 20, Personal Life Admin 14, Grow Peek Product Revenue 10, Next Career Move 6; 0 without a goal. This replaced the old 4 goals.
- Verified in his live tab (cmux browser eval + screenshot): galaxy renders 81 planets in 5 systems; sun click zooms in, Fit returns. Server restarted.

## 2026-11-19 (Darlene's design review, all five changes)
- Source: "Design Advice" Gemini notes + transcript, 2026-11-19 (Darlene Tjahjo). Her model: goals = planets, work items = landmasses, sessions = cities, roads between; flat; the group blinks when something needs you ("air control system"); blow things up.
- Built: (1) goal suns pulse amber with "N need you" while any item needs you; (2) "Next that needs you (N)" button + `n` key cycles through them and opens each; (3) clicking an item zooms into its session map: sessions as square cities on a ring around the item, spokes to the item, purple roads for spinoffs, live ones click to open; everything else dims; (4) shared project folders drawn as hexagon hubs (2-12 items each, 41 hubs) with dashed roads to their items, replacing 212 item-to-item project lines; hidden zoomed far out; (5) distinct shape per level (sun / circle / square / hexagon, legend key) and bigger items: goals packed by size, items never under ~10px on screen.
- Fixes found while testing: transcripts with no turns made the history start in 1970 (now skipped, and left off the session map); a hidden cmux tab (0 width) produced a negative zoom, so fitting now waits until the tab has a size.
- Verified in the automation Chrome: 3 goals pulse, n visits 3 needs-you items in order, Harness Doctrine Updates opens 4 cities + history. In Robert's cmux tab the page hadn't reloaded yet (hidden tabs don't tick; it reloads when shown). Not committed.

## 2026-11-19 (dock a session beside the map)
- Robert: clicking a session took him to its cmux tab and away from the galaxy; wants it in the right pane. Options: A dock the real tab, B read/reply view in the panel. Picked A.
- `/api/dock {surface}`: moves the session's real tab into the Overworld workspace (`move-surface`, then `split-off right`), focuses it, records home pane + index in `~/.overworld/dock.json`. Docking another first sends the current one back. `/api/undock` returns it to its pane at its old position (its workspace if the pane is gone, Scratch if that's gone too).
- Page: city click, history row click and "Show beside map" dock; "Go to tab" keeps the old jump; breadcrumb shows "Docked: <title> · Send back". The map refits its current level when the pane narrows it.
- The map keeps a docked session under its home workspace (state() reads it from the Overworld workspace), so its item, status and sorter attachment don't change. `/api/focus` on a docked tab focuses it in the Overworld.
- Gotchas found: cmux applies a move a moment after answering OK, so dock/undock wait until the tree shows the move (`_settle`, up to 3s); a dock record younger than 10s is trusted even if the tree lags; state() reads the dock record before the tree. Closing a docked tab clears the record.
- Verified with throwaway tabs: dock, undock to the same index, 3 back-to-back swaps under concurrent map polling, closed-tab cleanup. Page wiring checked in the automation Chrome with POSTs stubbed. Not yet done on a real session; not committed. Known gap: a cmux relaunch while docked leaves that tab in the Overworld workspace (new surface ids), move it home by hand.
- 2026-11-19 (later): leaving the docked session's item (opening another item, `n`, Esc/up a level, Fit, closing the panel) now sends the docked session home; opening another session already swapped. dock.json is written atomically (the map refresh had hit a half-written file: JSONDecodeError in state()). Docks and send-backs are logged in server.log. Verified with stubbed POSTs: opening its own item sends nothing, another item or the galaxy level sends /api/undock. First real dock seen: QUEST-480 Hunter cleanup from Parrots.

## 2026-11-19: Galaxy search
- Search box under the breadcrumbs (key `/`). `GET /api/search?q=` matches items whose name, goal, next, note, waits-on, people, projects, edited files or prompt text hold every word. Prompt text (last 300 prompts per transcript, 600 chars each, system-reminder/command tags stripped) is now cached in facts.json as `texts`; entries without it are re-read once.
- Matches get an orange ring and a name bubble; the rest dim. Bubbles that would cover a better-ranked one are hidden until you zoom in. Hovering a bubble shows the matched line; the hover card also shows it. Enter / Shift+Enter open the next / previous match; Esc clears.
- Verified in the automation Chrome: "hunter" 14 matches, stepping, clearing, no-match text, two-word query, matches survive the 3s refresh, no console errors.

## 2026-11-19: Galaxy motion pass
- Plain JS/CSS, no library (Magic UI / Animate UI are React+Tailwind; not worth a rewrite). All motion off under prefers-reduced-motion.
- Camera: one cancel token (`G.anim`, `gStop()`); grabbing the map or starting a new motion stops the old one. Fly-to uses an ease-out with ~2% overshoot (480ms). ⌘-scroll, ctrl-wheel and +/- zoom ease toward a target (`gZoomBy`). Releasing a drag mid-swipe glides to a stop (`gGlide`, 230ms decay). Two-finger scroll keeps the trackpad's own momentum.
- Fades: planets, links, roads, hubs fade 180ms on focus/search. Opening an item: spokes grow, sessions fade in staggered 28ms apart; search bubbles rise in staggered; the item panel slides in.
- Verified in the automation Chrome: one wheel notch zooms over ~100ms to the same final zoom as before, a 120px drag glides on, fly-to and city entrance render, no console errors.

## 2026-11-19: Galaxy legibility pass + minimap
- Worktrees (extra branch checkouts like parrots-nest-QUEST-477) fold into their main repo at read time (`main_repo()`, also by name when the folder is gone): 46 project hubs -> 35.
- Project roads and hexagons are off by default (storage key bumped to `ow.gkinds3`); a planet's roads still show on hover/open. Labels at galaxy level only for needs-you / working / hovered / search hits; inside a goal every active item is labelled; dormant items are faint 8px dots with no label. Other goals fade to 7% while you're inside one (`away` class, kept through `gStatusPatch`). Legend collapsed to one "Legend & filters" line (remembered).
- Minimap bottom right (moves left of the item panel) whenever the whole galaxy isn't in view: goals, item dots (blue working, orange needs you), and a rectangle for the current view. Click to fly there, drag to scrub. Camera tween factored into `gTween`.
- Removed the auto-open on arrival (`gCameFrom`): switching to the Overworld no longer flies into the item you came from; the camera stays where you left it.

## 2026-11-19: Reopen closed sessions into the dock
- Docking only ever worked for sessions with an open tab; clicking a closed session did nothing (user hit this on "New Discover Report Run", both sessions closed).
- Now a closed Claude session city is clickable: `POST /api/work/resume {id, transcript, dock: true}` reopens that exact transcript (`resume(..., transcript=)`), waits for the new tab to appear in the tree, and docks it. The panel's Resume became "Resume beside map" (latest session, docked). The flat Work view's Resume still switches to the workspace.
- Verified: client sends the right request (stubbed POST in Chrome); server path tested with a throwaway OWDOCKTEST tab: new tab visible after 0.2s, docked into Overworld, sent back to Scratch, closed.

## 2026-11-19: Depth pass (option B)
- Planets, suns and cities share one highlight-and-shadow overlay (`#gshade`), so they read as lit spheres; suns get a hot-core gradient (`#gsun`).
- Working items glow blue and items that need you glow amber (CSS drop-shadow on those only).
- Each goal sits in a faint coloured haze (`.nebula`, 5 hues); it fades with the other goal when you're inside one.
- Parallax stars: a canvas behind the map (`gStars`, called from `gApply`) with 3 layers that move 6%, 16% and 32% as much as the map. Redraw costs ~0.2ms a frame.

## 2026-11-19: Star-system pass (option A)
- Layout (`gLayout`): one orbit per item, gaps widen outward (36+4n world units), golden-angle placement nudged so planets keep 56 units clear. Needs-you items orbit closest. Dormant items form an outer asteroid belt (dotted `.belt` rings). Galaxy grew from ~2x to 6365x5126 world units.
- Planet look from a stable hash of the item id (`gHash`): gas giant (3 band patterns), cratered rock, ice (frost cap + thin atmosphere), ringed giant (ring drawn behind and in front). Idle planets get their own muted hue; working/needs/done colours unchanged. Size varies +-15% around the sessions-based radius.
- Suns: size grows with item count (46 + 8*sqrt(n), max 92); under 7 items an orange dwarf, under 14 a yellow sun, else white-hot. Each has a corona.
- Names: inside a goal, names show at any zoom and sit just under the planet. `gLabelCull` hides names that would land on another planet or name (needs-you and working keep theirs first); hover or pin shows a hidden name.

## 2026-11-19: Design-review fixes (Fable 5.2 review, all 12)
Review screenshots: `.shots/review-*.png`; after: `.shots/fix-*.png`.
1. Needs-you planets always show their name (amber, bold) at every zoom; the breadcrumb button names the next one ("Needs you: <title> (+n)").
2. `gAutoSys`: zooming in by hand past 2x the whole-galaxy zoom with a goal under the screen centre makes it the current goal (names + breadcrumb); below 1.5x it leaves.
3. A goal opens fitted to its inner 8 orbits (`s.inner`), not its full reach: zoom 0.27-0.38 -> 0.52-0.92; planets 21-54px instead of a flat 20px.
4. `gFit` keeps a 64px top band clear for breadcrumb/search. Inside a goal the floating title/count hide; the breadcrumb carries "N active · N needs you".
5. Amber only means needs-you: search rings/bubbles are white/blue, minimap goal outlines grey, goal counts muted, small-goal suns are red dwarfs.
6. Search never dims needs-you items; bubbles keep clear of the breadcrumb, search box and results list.
7. Header hint line shows galaxy keys while in the galaxy.
8. Minimap dots are fixed screen sizes: needs-you 4px with a pulse, working 2.5px.
9. Search results list under the box (title, status, goal, matched snippet). Arrow keys light the planet without moving the camera; Enter or click opens.
10. One-session items (47 of 63 active) open the panel without flying in or drawing cities; camera only moves if the planet is off-screen or under the panel. "Show/Resume beside map" is the filled primary button. The panel now starts below the header.
11. Systems pack to the real viewport shape (clamped 1.2-2.6); orbit gap growth capped at 64. Galaxy 6365x5126 -> 6394x4090, fit zoom 0.128 -> 0.145.
12. Idle hues limited to 240-340 (purple to rose). A ring now means "has an open tab" (ring shown via `.live`); surface type (gas/rock/ice) stays decorative. Legend explains colours and rings.

## 2026-11-25 (capture prompt: announce tab moves)
- `server.py` capture template, step 2: the agent now opens its reply with "Moved: <old workspace / tab> -> <new workspace / tab>. Same conversation." when it moved or renamed the tab, so an unexpected notification explains itself. Same rule added to `~/CLAUDE.md` Communication.
- Merged (PR #6) and live server restarted on it (pid 39499), 2026-11-25.
- Next: confirm the next capture that moves a tab opens with the Moved line.

## 2026-11-25 (UX audit, no code changed)
- Report: `plans/ux-audit-2026-11-25.md`; screenshots `.shots/ux-audit-01` to `-14`. 34 findings: 3 blockers, 16 major, 15 minor.
- Blockers: "3 needs you" missed 9 open sessions whose last reply asks for an action or decision (they read idle and sit on dormant planets); the galaxy shows no recap or reply box; Inbox Reply does nothing outside the Tabs view.
- Top change proposed: count an open ask as needs-you until answered or dismissed, and open on a needs-you list instead of the galaxy. Nothing built; Robert picks.

## 2026-11-26 (UX loop round 1)
- Loop approved; spec `plans/ux-loop/SPEC.md`, log `plans/ux-loop/runs.md`, backlog `plans/ux-backlog.md` (seeded from the audit).
- Checks: `evals/check_needs_you.py` (S1, frozen golden set), `evals/test_server.py` (read-only copy on :7718, POSTs stubbed, no threads, no model calls), `evals/walk.mjs` (S2, S3 via CDP on :9223).
- Round 1 (branch `feat/needs-you-from-reply`): "needs you" now comes from the last reply. `needs_you()` in server.py: waiting status, or an unanswered reply whose worked-out action is action/decision, or (before that action exists) an ask in its text. Actions are worked out for every unanswered reply, not only "waiting" ones. A session that needs you shows as "your turn"; a "waiting" one whose reply asks nothing shows idle. Compaction records no longer count as a new turn; claude-home transcripts are found under the home project folder.
- S1 3/19 -> 19/19 with 0 false flags; galaxy header 3 -> 18 needs you. S2 and S3 unchanged (2 clicks, 0 asks on the first screen): next items are #2/#3 and the needs-you list.
- Waiting on Robert: merge the PR and restart the live server; go/no-go on rounds 2-5 (projected above $20).

## 2026-11-26 (UX loop round 2)
- Branch `feat/needs-you-list` (stacked on round 1): "Needs you" list on the galaxy's first screen with the ask and a one-click Open per session; header count = sessions that need you. S2 2 -> 1 click, S3 0 -> 20/20.
- Round 2 Fable re-audit ran against the round 1 code on a :7718 test copy (PR #8 not merged yet); its findings go to `plans/ux-audit-r2.md` (local) and the backlog.

## 2026-11-26 (UX loop: Parrots Nest label)
- Robert ruled: when the requested work is done and the only ask is to start a fresh session (/spinoff, /compact), that is an FYI, not needs-you. Golden row "Parrots Nest" relabeled no (local file); the action classifier rules say so.
- `evals/check_needs_you.py --reclassify` re-runs the current classifier on the golden replies (one Haiku call per row, no cache). New rules: 16/18, 1/13. Old rules: 16/18, 2/13. The 2 misses and 1 false flag are on both, logged as backlog #44.
- Robert's second ruling: an optional offer that only repackages finished work (shareable page, Confluence doc, email draft) is FYI. Next steps that move the goal (commit, push, PR) should just happen, with a PR and tagged reviewer when one is needed; that rule went into ~/CLAUDE.md, not the classifier. Fresh classifier run after both rules: 17/18, 0/13 (miss: "Communication harness", which ends on an uncommitted note).
- Robert's third ruling: finished work left uncommitted is the agent's own next step, not needs-you. "Communication harness skills and hooks" and "Tenet Drafts Review" relabeled no; classifier rule added. Golden kinds refrozen on the new rules (`--refreeze`; labels untouched): S1 16/16, 0/15 false.

## 2026-11-26 (UX loop rounds 3 and 4, merged and live)
- Loop rule change from Robert: the agent merges its own PRs once S1-S4 hold, then restarts the live server on main (SPEC.md updated).
- Round 3 (PR #11): classifier rules on Robert's corrected labels plus a 3-vote Haiku majority (single calls flipped borderline rows). S1 15/17 -> 17/17, 1 false of 14 ("Tenet Drafts Review"; Robert's main-checkout golden copy still says yes, open question).
- Round 4 (PR #12): Reply opens the reply view from every view; Reply button on each needs-you row. Backlog #3 fixed. S2 1, S3 18/18, S4 3 / 18.
- Live server restarted on 2334b04 (pid 19971).
- Waiting on: the round 3 Fable re-audit (`plans/ux-audit-r3.md`, local) to land findings in the backlog.
- Next: backlog item for the action cache keyed by reply text only (old-rule verdicts persist until a new reply); then #35 (three needs-you counts) and #36 (flagged session with no planet).

## 2026-11-26 (UX loop round 5, merged and live)
- PR #15 fixes blockers #45 (action cache now keyed by rules hash + reply) and #46 (task notifications and interrupt markers no longer count as Robert's turn). Live page now flags AI PM Grade and Liked AI Stories and leaves Parrots Nest and Jev Router Terminal unflagged.
- New checks: `evals/check_needs_you.py --live-path`, `evals/test_last_reply.py`. S1 17/17, 1 false of 14; S2 1; S3 17/17; S4 3 / 22.
- Live server on 1c6aa2f (pid 38555).
- Still open with Robert: "Tenet Drafts Review" label (in-session no vs main-checkout golden yes).
- Next: #35 (views give 18 vs 17 for needs you), then #36.

## 2026-11-26 (UX loop round 6, merged and live)
- PR #17 fixes blocker #35: every needs-you count is the same set of sessions (19 live in every view). Exited agents with an open ask show as waiting with an "agent exited" note, and `/api/send` refuses their tabs so a reply can't run as a shell command.
- Live server on 3d11381 (pid 53181). S4 2 / 22.
- Next: #36 (a needs-you session on no work item has no planet: Liked AI Stories today), then #2.

## 2026-11-26 (Impeccable UI/UX critique + cockpit overhaul; PR #19)
- Updated Impeccable skill to v4.11.1 (`npx impeccable update`), added `PRODUCT.md` and `.impeccable/config.json` (`buildPath: "code"`), and recorded the baseline dual-agent audit in `plans/ux-audit-ui-2026-11-26.md` (local only; baseline score **15/40**).
- Rebuilt `index.html` into a unified dark cockpit (integrating PR #17's `t.exited` flag and session-level `needCountOf` tallies):
  - **Triage default view (`1`/`t`):** Prioritized 2-column `Needs you` queue (recent <24h asks first, exited agents clearly marked `Ended` with `Resume` instead of broken Reply, `Dismiss` + `Dismiss older` with Undo toast, 2-click armed inline decision option chips) above a unified `By workspace | By goal` board with full readable titles, compact counts, and collapsed dormant/capture folds.
  - **Universal Session Sheet:** Merged Reply + 5-tab Turn Diagnostics (`Timeline`, `Waterfall`, `Agents`, `Context`, `Handoffs`) reachable from every view with preserved Reply drafts across tab switches, disabled empty Send, explicit `Open tab` / `Dock beside` / `Dismiss` / `Close`, and fixed `span()` collision (`fmtSpan()` vs `spanBetween()`).
  - **Links (`2`/`w`) & Galaxy (`3`/`g`):** Responsive 900px split-pane support (`52px` single-row header, `0px` horizontal overflow across all views), muted Links wires until hover, uncluttered Galaxy without permanent `.gneeds` rail (optional drawer at all widths), dynamic collision-free system/planet/history-date labels (`0` SVG collisions at 1440px and 900px), fixed 0px search dropdown, `gStop()` cleanup on view switch, 2-click arming on destructive/LLM controls (`Park`, `Auto-name`, `Regroup`, `Sort`), global `/` search covering live sessions + dormant items, `?` shortcuts modal with focus trapping/restoration, and non-destructive poll error banner.
- Verified on read-only test server (`:7721`) via `impeccable detect --json` (`[]`, exit 0), `evals/walk.mjs` (`S2 = 1` click, `S3 = 18/20` above fold), automated Chrome CDP measurements at `1440x900` and `900x900` (`0` console errors, `0` visible WCAG AA contrast failures, `0` horizontal overflow, `0` SVG collisions), and a second independent dual-agent re-critique (score jumped `15/40 -> 28/40` on pass 1, followed by fixing all 6 remaining pass-1 findings in pass 2).

## 2026-11-26 (Tenet Drafts Review label)
- Robert ruled "Tenet Drafts Review" yes: its reply opens by asking him to edit the tenet drafts and answer their open questions. The earlier no was judged on a 1,500-character excerpt that cut that ask.
- Golden excerpts refrozen to the last 8,000 characters the live classifier reads (16 of 31 rows lengthened). S1 18/18, 0 false of 13 on frozen, reclassified and live-path runs. Golden set stays local.

## 2026-11-27 (Light spatial UI overhaul: Galaxy default, Obsidian Dark + Daylight Light, non-blocking Peek)
- Replaced the boxed Triage grid with a borderless spatial UI (Obsidian Dark default + Daylight Atlas Light toggle via header or `t`, 48px single-row header, zero wireframe card borders, zero repeated row button clusters):
  - **Galaxy (`1`/`g`, default on load in dark mode):** Minimalist cartographic constellations with crisp hairline orbits, body-aware + title-aware label culling (`0` overlaps), `All | Needs you` spotlight dimming, hover ask preview cards, floating `Next need` / `Fit` / `Hide dormant` / `Links & Legend` HUD, and smooth pan/zoom/minimap/cities.
  - **Spaces (`2`/`s`):** Bird's-eye spatial map of Scratch + workspace groups (`By workspace | By goal | Wiring`), drag-and-drop move/split/group/merge preserved, plus diffed DOM patching on the 3s poll (`patchSpacesWorkspaceInPlace`) so hover, focus, and scroll survive ticks without rebuilding `<main>`.
  - **Inbox (`3`/`i`):** Fast keyboard triage split (`356px` rail + live markdown/decision/composer + 5-tab Turn Diagnostics + recent tool steps), diffed across 3s polls so active drafts never reset.
  - **Unified non-blocking Peek drawer:** Shared 500px right slide-over for both Galaxy work items (History SVG, Linked items, Projects/PRs/Slack/Files, Dock/Park/Done/Resume, inline Reply) and Spaces sessions (Decision box, quick options, Markdown, Reply composer, 5-tab Diagnostics) with no modal blackout scrim.
- Verified on read-only test server (`:7721`): `impeccable detect --json` `[]`, `evals/walk.mjs` `S2 = 2` clicks (`/api/dock`), `0` console errors, `0` label collisions, `0` horizontal overflow at 1440x900 and 900x900, and Spaces DOM identity preserved across 3s poll (`pollStable: true`).

## 2026-11-27 (product self-interview, no code changed)
- Robert: "not seeing the progress I wanted." Report: `plans/product-eval-2026-11-27.md` (agy's independent interview to be appended).
- Measured: 18 needs-you, 12 of them 5.9d old, flat since 11-26; 3+ live false flags while golden S1 is 18/18; 128 work items, 0 ever parked or done; no view-usage logging; most checks synthetic.
- Proposed north star: open asks older than 24h (today 18). Proposed next build: drain pass (Reply / Do it yourself / Block time / Dismiss) + auto-park dormant items. Cheapest test first: view + verb logging and one hand-tagged pass over today's 18.
- agy interview appended; it agrees on the metric and the cuts, and found true ask ages are 6.5-47d (backlog #48). Waits on: Robert picks the next build.
- 2026-11-27 (later): prototypes got Undo for Dismiss/Block (toast), auto-advance to the next oldest ask once a task is clear, and colors as :root tokens (PRs #23, #25). New `keep_asks` thread logs {open, stale} every 10 min to `~/.overworld/asks.jsonl`; `/api/asks-history` feeds a header sparkline (goal line at 5) and "since yesterday" change (PR #24; first reading 18/18 at 4:27 PM). Live server restarted on it (pid 65868). Still waiting on Robert's pick of A/B/C.
- 2026-11-27 (later): Robert liked the time rings but wanted them grouped and in colour. Added D Rings (`/proto/rings.html`): same log time scale (center = just replied, dashed ring = 7d), two layouts on `v` / toggle: One scope (each goal a coloured slice with name + count, rim band) and Per goal (one coloured scope per goal, busiest first). Goal hues = dataviz dark categorical slots 1-6, validated on #0e1118 (adjacent + wrap pair pass). Sweep removed. Edge labels flip inward. 0 overlaps, 0 off-screen in both layouts at 1440x900, with and without the panel.
- 2026-11-27 (later): D Rings restyled to Anthropic's brand at Robert's request, soft blue instead of orange: ivory #FAF9F5, text #141413, warm grays (#E8E6DC/#B0AEA5), Poppins headings + Lora body (Google Fonts), accent #6A9BCC. Goal hues re-picked and validated on ivory: #4F8AC9, #C2475A, #00968A, #B8862A, #9A4F8C, #5F8A3A (tightest adjacent pair teal/rose CVD 7.2, legal with the name labels). One-scope layout centered so goal labels clear the panel.
- 2026-11-27 (later): Robert asked whether distance = importance and what a burst does. Added a "Distance means" switch to D Rings: Waited (center = just replied), Oldest first (center = waited longest up to 14d, grey stale band past 14d), Priority (score = someone else involved 35% + decision 20% + agent alive 15% + wait up to 14d 30%, faded past 30d; tiers Now/Soon/Later/Low), Lanes (rings = someone else involved / decision / quick reply / work block / stale >14d / nothing needed). "Someone else involved" = work item asked_by or people (7 of 18 today); dark ring + first name on the blip. "Simulate burst" adds 12 made-up asks (<1h). Measured with the burst: Waited 7 stacked markers, 8 names hidden; Oldest first 1 / 5; Priority 0 / 8; Lanes 0 / 5. Oldest/Priority keep a hole in the middle (centre has the least room). Ring labels drawn last and treated as label obstacles: 0 overlaps in every mode.
- 2026-11-27 (later): Robert picked Lanes. `/` now serves `proto/rings.html` (Lanes default, key `ow.rings.dist2`); the earlier map moved to `/classic` (header link "Classic map"). Usage logging: page opens, layout/distance switches, panel opens and verbs POST to `/api/log` → `~/.overworld/view-log.jsonl`. Revert the default by pointing "/" back at index.html in server.py.
- Next: read view-log.jsonl and asks.jsonl after a week; north star = asks waiting over 24h under 5.

## 2026-11-29 spinoff.sh guard
State: spinoff.sh now aborts when `cmux identify` returns caller null (happens after a tab is moved to another workspace) or when new-surface returns no child id. Before this, an empty child id made rename-tab/send hit the default tab (it renamed and typed into Personal Brand Beliefs once; cleaned up). Override for moved tabs: SPINOFF_PANE=pane:N SPINOFF_WORKSPACE=workspace:N. Waits on: nothing; ships with the Monday setup-sync. Next: if moved tabs stay common, resolve the pane from CMUX_SURFACE_ID via cmux list-panes instead of the env override.

## 2026-11-29 interaction-quality review (no code changed)
- Report: `plans/interaction-quality-eval-2026-11-29.md`, against `~/.claude/interaction-quality.md`. Rings view only.
- view-log: 0 verbs ever, 10 distance switches, 3 panel opens. Asks over 24h fell 18 -> 5 with no map verbs, so asks are cleared in the tabs.
- Top fixes: bind the r/d/b/x/o keys the tooltips promise; focus the reply box on open; remove the ask locally at once; hide the 4 distance modes, burst and prototype links behind one menu.
- Shipped (PR #30, merged db7e9cb, live: pages are read per request, no restart): all nine fixes; check `evals/interaction_quality.mjs` 10/10 on the test server (run the test server outside the sandbox or it sees no cmux sessions).
- Found after: the pinned Overworld pane shows `/classic`, not Rings, so the fixes are not in the page Robert looks at, and the 0-verbs reading in view-log may only mean classic does not log verbs. Waits on: Robert picks which page the pane shows.
- 2026-11-29: Robert switched the pinned pane to Rings (`/`). Next: read view-log.jsonl in a week for verb use; until now classic did not log verbs.

2026-12-05 (retro sweep): spinoff.sh now finds a moved tab's pane itself: it scans `cmux list-workspaces` / `list-panes` / `list-pane-surfaces --id-format uuids` for CMUX_SURFACE_ID before falling back to the SPINOFF_PANE override. Tested against a stub cmux only (moved tab, not found, override); not yet run in a live cmux tab. If the live list commands print a different format, the scan finds nothing and the old error returns. Ships with the Monday setup-sync.
- 2026-12-10 (later): CSS colours as :root tokens. Garden: each ask that leaves the queue (seen last load, gone now) plants a flower on the island, bright for 7 days; pill "Garden · N cleared · M this week"; stored in localStorage `ow.island.garden` (per browser, starts empty; a closed session counts as cleared). Walkthrough shots research/island-{1-open,2-ask-open,3-return,4-garden}.png. Waits on Robert trying it for a day.

## 2026-12-11 (capture box: paste and remove screenshots)
- Cmd+V in the open capture box attaches the clipboard image as a chip (several allowed, the same image is not attached twice); every chip, screenshot or link, has a larger × that drops it. If the clipboard also holds text, Cmd+V pastes the text only. A removed screenshot's file stays in `~/.overworld/captures/`, it is just not sent.
- Verified in the live box with sending stubbed: paste, no duplicate, second image, remove screenshot and link, sent text lists only what is left, plain text paste same as before.
- Testing: `hs -c 'dofile(...)'` of the full config hangs the `hs` client (it reloads `hs.ipc`) although the code runs; wrap it in an alarm and read the log with a second `hs -c`.

## 2026-12-11 (notch island directions, prototype only)
- Robert: the Vorssaint island's agent panel (cost, tokens, running timers) does not help him act. Prototype: `/proto/notch.html` (A Next decision, B Three piles, C Catch-up, D Only when it matters). Reads live `/api/state`; every action is simulated.
- Measured 2026-12-11: 43 of 75 tabs need him; 16 are decisions, 11 of those with ready-made options.
- Finding: worked-out options are not always exclusive (List Building Fixes lists three separate approvals), so A uses pick-then-send, never one-press send.
- Vorssaint 3.4.6: no way found to add a custom panel (checked its binary and settings, not its source). Planned route is a Hammerspoon webview at the notch, like the capture box, using the existing `/api/send` and `/api/focus`.
- Waits on: Robert picks a direction.

## 2026-12-11 (Farm concept, prototype only)
- `/proto/farm.html`: each goal is a fenced field (sized by item count, squarified to fill the viewport), each open work item a plant. Ripe = ask waiting (age tag, click opens the reply panel), wilting = ask over 7 days (brown, drooping, red tag), growing = agent working (sways), seedling = open, nothing needed. Hypothesis: growth states read at a glance, and the barn tally ("N harvested · M this week", localStorage `ow.farm.barn`) is a reward that brings Robert back.
- Harvest is keyed by session, not by session+ask time: keying by ask time (as the island garden does) counted 7 of 11 "harvests" in 2 minutes that were agents finishing another turn while still asking. An ask back within 60s (Undo, failed send) leaves the barn again. The island garden still has that false-count bug.
- Verified at 1440x900 and 900x700: 0 console errors besides favicon 404, 0 tag/sign overlaps, no scroll. Shots research/farm-{1-open,2-panel,3-900}.png. Harvest tested with a fake entry in the test browser only, then removed.
- 2026-12-11: island garden fixed to key by session (same false-count bug Farm found). Waits on: Robert demos island/harbor/farm/city and picks which to keep.

## 2026-12-11 (agent island, live trial of A + D)
- Robert picked A + D. Live: `hammerspoon/island.lua` (window, hotkey ctrl+alt+cmd+I, focus return) shows `/proto/notch-live.html` under the notch, or top centre on a monitor without one. `hammerspoon/init.lua` loads it; `~/.hammerspoon/init.lua` is a copy of that file (backup `init.lua.bak-2026-12-11`).
- Closed: first alert + decisions left. Open: alerts (finished in the last 30 min, or a turn past 10 min), then one decision. Numbers pick, Enter sends after 5 s, Z undoes. Before sending it re-reads the session and refuses if that question is no longer the latest reply.
- Left out: Stop (the server has no route for it; Open tab + Esc does it), weekly limit, asks of kind "action" and exited agents (both stay in Overworld).
- Server fix: a local command such as /reload-plugins counted as Robert's reply in `last_reply`, which hid the tab's open ask. Two new cases in `evals/test_last_reply.py`. Such tabs can still read "working" on the map; the island ignores them because their newest turn is the assistant's.
- Verified on a throwaway Haiku tab: pick, undo (never arrived), answer (arrived), stale answer refused, click / Esc / hotkey, focus returns to cmux. Not tested: the notch itself (Robert plugged in a monitor mid-test), "Ask for status" on a running agent, full-screen apps.
- The window stays 1 px tall when empty, because macOS suspends a hidden page's timers.
- Vorssaint: `notchAgentsEnabled` set to false, rest untouched. Settings backup `~/.overworld/vorssaint-settings-2026-12-11.plist`. Undo: `defaults write com.vorssaint.utils notchAgentsEnabled -bool true`, then restart Vorssaint.
- 2026-12-12: both islands hide over a full-screen app or video. Agent island: `place()` sets alpha 0 and 1 px when the main screen's Space is full screen; the hotkey should still open it there (not tested). Vorssaint: `notchHideInFullscreen` set to true (backup `~/.overworld/vorssaint-settings-2026-12-12.plist`). Verified with a full-screen web video in Chrome, on the built-in display only. A player that covers the screen without macOS full screen is not detected by the agent island.
- Trial: on 2026-12-18 count `island` / `answer sent` rows in `~/.overworld/view-log.jsonl` (the first two on 2026-12-11 are tests). Almost none = drop it.

## 2026-12-12 (captures no longer pull cmux forward)
- Cause, from the macOS log (`log show`, SETFRONT lines) and `view-log.jsonl`: after Send, Hammerspoon stayed the front app, so the next keys typed went to the closed island. Its key handler ran anyway: "o" = Open tab, which focused cmux (08:41:14). "s", digits and Enter could also have acted on a decision.
- Fix: the island ignores keys unless it is open (`proto/notch-live.html`); closing the capture box gives the keyboard back to the app used before (`island.giveBack` in `hammerspoon/island.lua`), and does nothing if Robert already switched apps or a new box is open.
- White Hammerspoon Console window: opens when `open -a Hammerspoon` runs while it is already running. `hs.openConsoleOnDockClick(false)` stops that. Restart it in the background with `open -g -a Hammerspoon`.
- New tabs from a capture did not change the front app (08:41:09 capture, same log).
- Verified: stubbed page test (closed: 1, Enter, s, o send nothing; open: o opens the tab), hand-back in 4 simulated cases, console stays closed on reopen. Not verified: a real capture followed by typing in another app.
- Vorssaint "Focus follows mouse" turned off 2026-12-14 (Robert's decision). Vorssaint made switches on 12-12 (08:41:04 Chrome, 08:42:17 cmux) and on 12-14 at 09:02:14 (Chrome, while the capture box was open; 1 s later the box was in front again). That fits capture wd765585f, "attention changes while I'm writing". Not proven that the setting, rather than its app switcher, made them: confirm with a long typed capture. Backup of all settings: `~/.overworld/vorssaint-settings-2026-12-14.plist`; undo: quit Vorssaint, `defaults write com.vorssaint.utils focusFollowsMouseEnabled -bool true`, reopen.

## 2026-12-13 (Village concept, prototype only)
- Robert rejected Island, Harbor, Farm and Night City: "none of them have enough motion to really feel alive". New page `/proto/village.html` (2D canvas, no libraries): every moving thing is a session.
- Motion = data. Working: labours at its hut, and the motion follows its last tool call (`/api/steps`: command = hammer, edit = bricks, read = lens); each new tool call throws one brick. New ask: walks to your door and joins the line, oldest first. Answered: takes a letter and walks back; dismissed or blocked: leaves without one; closed: walks off the map. Age: fidget under a day, wave from 1 day, jump with both arms from 3 days. Open an ask and that person steps up to you. Smoke = item touched in 24h, small runners = running subagents.
- Arrivals since the last visit walk in on load (`localStorage ow.village.seen`). The page polls `/api/state` itself every 3s, because common.js leaves out working sessions whose item is dormant.
- Verified at 1440x900 and 900x700: arrival, answer, dismiss and close staged on the live feed with sends blocked; held verb key does nothing; 60 fps; still under prefers-reduced-motion; 0 console errors. Screenshot and screencast in `.shots/` (gitignored: they show session names and this repo is public).
- Found in common.js, worked around in village.html only (Rings and the other views still have it): after the panel has been open through one 5s refresh with the reply box focused, a verb acts on a stale copy of the ask, so it clears but the panel does not move on to the next ask.
- Return visits open with "Since you last looked: N new at your door, M left the line"; a first visit says which key to press.
- Waits on: Robert demos it. Then ask whether to delete the four older concepts. Kill check: `village` opens in `~/.overworld/view-log.jsonl` near zero after a week = drop it.

## 2026-12-14 (step queue: approved plans run themselves)
- Robert approved three habits from Kun Chen's workflow video (rules: `~/.claude/workflow-doctrine.md` §3b). This is the third: `steps.py` queues a plan's steps; each opens its own tab when the steps before it report done with proof.
- Event-driven: the finishing session runs `steps.py done`, which opens what it unblocked. No server thread. State in `~/.overworld/steps.json`. Adding a step to a running plan clears its approval until `start` is run again.
- Rings draws each waiting step as a dashed dot with a line to every session it waits on, in the nearest clear spot.
- Verified: `evals/test_steps.py`; a real two-step run in live tabs (step 2 opened 0.3 s after step 1 reported done and used its result); map drawn at 900 px in both layouts with staged steps.
- Known limit: the classic map and the notch island do not draw waiting steps.
- Check on 2026-12-28: no plans queued in `steps.json` by then = drop it.

## 2026-12-14 (Village in 3D, with links between sessions)
- Robert: how do we see sessions interact, above all spin-offs; and the page was "still too 2D". `/proto/village.html` is now a three.js scene (same page, same state logic): stepped land, shadows, drag to turn, scroll to zoom, `0` resets. Names and ages stay flat text on top. Needs the jsdelivr CDN, like Island.
- Spin-offs: a dotted arc runs parent to child for every pair with both tabs open; hover or open one and its family lights up. Opening shows a "Linked sessions" card: who it came from or started, state, and the Goal line of the brief handed over. A new spin-off walks out of its parent. Source: `edges` in `/api/state`.
- Messages: a letter flies when a working session's newest tool call is SendMessage and the address matches an open tab's name. Not drawn: messages sent to a socket address, subagents, or a name that has since changed; and past messages.
- Measured: 73 spin-offs on record, 6 with both tabs listed (1 of those a dead shell). The rest are closed tabs, not lost ids (checked against transcripts).
- Verified at 1440x900 and 900x700: spin-off, message, arrival, dismiss and undo staged with sends blocked; one real spin-off drawn live; 60 fps, 4.3 ms per frame; still under reduced motion; 0 console errors.
- Found, not fixed: a "needs you" session with no readable last reply cannot be dismissed (no text to key the dismissal on).

## 2026-12-14 (a closed step tab is flagged)
- Closes the known limit above. The server checks every 15 s while a plan has running steps; a tab missing on two checks in a row marks its step closed, logs it, and sends one cmux notification on the Overworld tab. Pages built on `proto/common.js` (Rings, Village and the other concepts) show a bar with Reopen and Stop plan. The classic map does not.
- Reopen resumes the step's own session from its launch folder (claude only finds it there), or restarts from the brief if there is no transcript. Resuming it by hand in any tab also clears the flag.
- Log: `~/.overworld/steps-log.jsonl` (opened, done, closed, reopened, stopped).
- Not flagged: a tab still open whose agent has exited.
- Audit by Fable 5.2 (same day; read-only, writes blocked), 12 findings, all applied in `village.html`; `common.js` untouched. Robert's question was "how do I know the direction of the spinoff?": arcs now have a dot at the parent and an arrowhead at the new session, readable in a still and under reduced motion; lit families say "Parent" or "Spin-off 4.6d ago"; the card is grouped "Came from" / "Started N" and sits in the empty part of the side panel; links pass through closed sessions and say how many.
- Also from it: door at the head of the line with a "Next" tag, captions avoid the age tags, full-width staggered names, opening a session frames its whole family, "quiet for 31m" in red when a working session's last step was a reply over 10 min ago, messages stay as blue arcs for 10 min, left-drag moves and right-drag turns, `Z` undoes, empty houses step back. Arcs are drawn only while the page is open: it does not know about earlier messages.
- Not taken as written: verb letters on the panel buttons and reopening the ask after undo (both need common.js, which the live Rings view loads).

## 2026-12-14 (agent island off the tab strip)
- Robert: the closed island pill ("13 to decide") hung below the menu bar and covered Chrome's tabs. Closed state now lives in a Hammerspoon menu bar item ("◆ 13", full text in its tooltip); click it or ctrl+alt+cmd+I to open the panel. Closed, the webview stays 1 px at alpha 0 so its timers keep running. The open panel is unchanged.
- The item sits left of Vorssaint's "<<" hide toggle, so Vorssaint hides it until Robert cmd-drags it to the right of "<<".

## 2026-12-10 (phone view, branch feat/mobile-view)
- Done means: `/m` on the same server renders at 390x844 with no sideways scroll; the your-turn queue comes first (title, workspace, who asked, the ask, answer chips); a chip sends through the same `/api/send` call the desktop chips use (verified against the stubbed test server, never a live session); the other sessions follow grouped by workspace with status and a one-line recap, read-only; desktop `/` and `/classic` unchanged; bind host configurable by env var, default still 127.0.0.1.
- Built: `mobile.html`, served at `/m`. Reads `/api/state` and `/api/triage` every 5s (no new endpoint). Your-turn queue first, oldest first like the Rings queue: title, workspace, age, "asked by" (latest `asked_by` on the tab's work item, from `/api/work/sender`), Decision/Action tag, the worked-out ask, answer chips, a reply box, and the full last reply folded. A chip takes two taps (arm, then send) like the desktop chips and posts `/api/send {workspace, surface, text}`, the same call and body as `proto/common.js`. The card leaves at once; a failed send brings it back with the reason in a toast and the draft kept. Asks dismissed or blocked on the desktop stay out of the queue (same ask key); they and sent ones show in the lower list as "Your turn, dismissed/blocked/sent". Below: agent sessions grouped by workspace with status, age and a one-line recap, read-only; plain shells counted, not listed. Light and dark themes.
- Bind host: `OVERWORLD_HOST` env var (default `127.0.0.1`, unchanged). For phone access later, start the server with `OVERWORLD_HOST=<tailscale ip>` once Tailscale is installed; nothing listens beyond localhost today.
- Verified on the stubbed test server (`evals/test_server.py 7723`, run outside the sandbox) in the automation Chrome at 390x844 (mobile, touch): 33 your-turn cards, 11 with chips, 10 with a sender; page width 390 (no sideways scroll); chips 44px tall; one chip double-tap produced exactly one stubbed `/api/send` with the right surface and option text, card gone at once, count 33 -> 32, toast shown; a forced 502 brought the card back with the error and the draft; 0 console errors. Screenshots (local, `.shots/` is gitignored): `mobile-01-top.png`, `mobile-02-chip-armed.png`, `mobile-03-everything-else.png`, `mobile-04-dark-chips-sender.png`. Desktop `/` and `/classic` files untouched; `server.py` only gained the `/m` route and the host variable.
- Not verified: a real phone (needs Tailscale), Safari/WebKit rendering, a send into a live session (deliberately not done). Live server not restarted: `/m` exists on it only after this branch merges and the server restarts.

- 2026-12-15: resume() fix (69aa435). A work item's session reopened in Scratch when its last workspace was gone, with no filing step, so it stayed there (Help Aaron Request, reopened 12-14 12:15 by a capture). Now the resume prompt carries the capture filing rules + workspace listing. Server restarted (pid 32926). Not yet exercised on a live resume. Related gap: claude-multiplayer/trigger/watch.py ("!r" Slack trigger) never acks in Slack; waiting on Robert: (1) eyes on pickup + check when done, (2) eyes + "On it" reply, or (3) no ack.

- 2026-12-16: island.lua was missing from the live checkout (it was only on the unmerged sync branch), so the Hammerspoon reload failed and opened its console. PR #32 merged it to main and main was merged into this branch. The capture box also lost the keyboard mid-sentence because island place() called show() on every size report, and show() makes the island the key window. PR #38 (merged) calls show() only when the island is not visible. Checked live with a test text box, not yet in a real capture.

## 2026-12-18 (capture box: faster with Slack in front)
- `~/.hammerspoon/init.lua` `hoverCopyLink`: after pressing L it checks the clipboard every 20 ms instead of waiting a fixed 0.6 s. With the click and clipboard stubbed: 0.44 s when the link lands after 0.08 s (was 0.95 s), still 0.95 s when the mouse is not on a message. Not yet verified with a real press in Slack; each press logs its waits to `~/.overworld/capture-timing.log`.
- The 0.35 s before L stays: pressed before the menu opens, L is typed into the Slack message box.
- Main cause of a slow box: `captureView:hswindow()` lists the windows of every running app, and its first call after a Hammerspoon start froze Hammerspoon 1.5 to 3 s before the box could draw. Now called only if the page reports no keyboard focus after 0.3 s. First open after a restart: 1.9 to 3.3 s before, 0.11 to 0.14 s after (2 restarts, 8 opens, typed key landed in the box each time). Not measured: whether that freeze also came back hours into a run. After 5 idle minutes it had not.
- Tried and dropped: preloading a hidden box. The page was never the slow part.
- `hammerspoon/island.lua` has the same `hswindow()` call when the island opens; not changed.
- Testing: `hs -c` clients leave Hammerspoon's ipc "already recursing", which breaks opening the box from later test calls. Test from a temporary `dofile` line in init.lua instead, then restart Hammerspoon. Backup: `init.lua.bak-2026-12-18`.

## 2026-12-21 (which tab do I go to: main vs spin-off)
- Robert: hours after a /spinoff, "Deal Stage Audit" and "Weekly Deal Stage Audit" look like two equal tabs; he can't tell where new questions go. He asked for options.
- Found: the child finished its brief (the Monday job), then kept taking new work (per-AE tabs, AE DMs) while the parent also took edits. Labels alone do not fix that; the child also needs a scope rule.
- Trial labels applied by hand to that pair: "MAIN: Deal Stage Audit" and "↳ Monday run + AE DMs". Nothing else changed: spinoff.sh, the /spinoff skill, the status line and auto-name are as before. Auto-name would overwrite the labels.
- Options given: A labels only; B labels + one front door (recommended); C no visible child tab. Robert picked B the same day.
- Built B: `spinoff_role.py` (register / tell-main / done / hook), one file per spin-off in `~/.overworld/spinoffs/<session id>.json`. `spinoff.sh` labels the tabs and picks the child's session id, so the link does not depend on cmux tab ids, which change on relaunch. The status line shows the scope; a UserPromptSubmit hook repeats it every prompt; auto-name keeps the marks. Skill rules updated.
- Verified live with a throwaway spin-off: labels, scope line, an out-of-scope request passed to MAIN, and "✓" after approval. Auto-name checked with stubs. Not tested: a real cmux relaunch, MAIN closed, `/clear` in a spin-off (new session id, so it loses its scope line).
- Deal Stage Audit pair moved over: the Monday tab is "✓", MAIN owns the 5 unsent AE DMs (waiting on Robert).
- Undo: remove the `spinoff_role.py hook` entry in `~/.claude/settings.json` (backup `settings.json.bak-2026-12-21-spinoff`).

## 2026-12-21 (where PR reply tabs go)
- Robert: "PR 634" and "PR 638" sat in Connect/Discover next to unrelated work; he proposed one space for all PR replies.
- Cause: pr-autopilot sends a reviewer question it cannot settle to `/api/capture`. That opens or resumes a tab in Scratch, and the tab files itself by `FILING_STEP`, which only says "a workspace below fits", so it matched on product (Discover).
- Trial, by hand: new workspace "PR Replies" in the Work group holding both tabs. No code changed, so the next PR tab still files by topic.
- Also seen: 634 and 638 are one job (one-model reports). Both tabs are changing which earlier report a new one is compared with, and both PRs edit `coordinator.ts`.
- Options given: A) PR Replies, one tab per PR; B) PR Replies, one tab per job, titled by the question, closed at merge (recommended); C) file by job, no PR space. Robert picked B the same day.

## 2026-12-21 (PR Replies, one tab per job: built)
- Robert picked one tab per job. `pr_reply()` in server.py handles notes about reviewer feedback on his own PRs; how it behaves is in README.md, checks are in `evals/test_pr_replies.py`.
- A job is a work item with `prs` ({url: title}). Match order: PR already on a job, then PRs Claude Code recorded in the job's sessions (`pr-link` records), then one Haiku call (about $0.001).
- Real-PR check: 638 and 639 matched 634's job; three unrelated PRs did not. Frontend 1386 was missed when only 634 was on the job, so a frontend half can open its own tab.
- Not yet seen: a real reviewer comment arriving through it, and a real tab closing after a merge.
- Live since 15:34 (PR #40, server restarted). 634, 638, 639, 642 and frontend 1386 are one job, "One-Model Reports", in the tab that had 634; the finished 638 tab was closed (resumable from its transcript). Job list backup: `~/.overworld/work.json.bak-2026-12-21-prs`.

## 2026-12-21 (PR tree on a job, merge order in the autopilot)
- Robert asked whether PR tabs should show parent and child like spin-offs, then said "both": the tree here, and a merge-order fix in pr-autopilot (its CONTEXT.md).
- Not MAIN/↳ tabs: one tab owns the whole job. The tree is `pr_tree()` in server.py, drawn by `prTree()` in `proto/common.js`.
- Checked on the real job: 7 (tools-discover-ops) > 634 > 638 > 1386, 639, and 642, the only one built on another's branch.
- 2026-12-21, later: the tree is not visible to Robert yet. The pinned tab is on `/classic` (Galaxy), and the tree is only in the `proto/` views. He is also unsure about the Rings radar. Moved to the spin-off "Overworld main view" (`~/.overworld/handoffs/2026-12-21-overworld-main-view.md`); waits on his pick of a view there.

## 2026-12-21 (main view: context board and a rough list)
- `plans/main-view-context.html`: goals, jobs, questions, project questions, success signal and no-gos for the main view, in the format of a design team's context board Robert pointed to. Ends with how Galaxy, Rings, Village and the new list answer each question.
- Rough candidate `proto/list.html`: the ask itself on each row, ranked by people involved, decisions, quick replies, longer work, then over 14 days and restarted sessions with no question recorded. PR count on the row, PR tree in the panel. Spin-off links are not shown yet.
- Found: Galaxy's "Next need" opens a recent ask, not the oldest, and its Inbox shows ages from the last cmux relaunch (a 26-day ask reads "3d").
- Same brief given blind to a second model (branch `proto/main-view-agy`).
- Robert picked the list with a map one click away (over Village and a repaired Rings). `/` now serves `proto/list.html`; Galaxy stays at `/classic` ("Map"), Rings at `/rings`. The map now links back to the list; before, nothing led back, which is a likely reason the pinned tab kept ending up on `/classic` (not proven).
- Added for it: "Came from" / "Spun off" on rows and in the shared panel; the list reloads itself when the page files change, never over a half-written reply; a verb pressed after a 5 s refresh now clears the ask at once in every `proto/` view.
- Live 2026-12-21 (PR #42, server restarted): the pinned tab is on `http://127.0.0.1:7717/`. The second model's blind version was also a ranked list with the panel beside it, sorted mostly by age; copy in `.scratch/main-view-agy.html`. The second-model review found 8 bugs in the list, all fixed before merge.
- Read back 2027-01-04: `verb` rows in `~/.overworld/view-log.jsonl` after an `open` / `list`, and asks waiting over 24h (24 of 27 on 2026-12-21, aim under 5). No verbs = the list did not help either.
- Live 2026-12-21 19:27: PR #43 merged into main and into PR #39's branch (conflicts in FILING_STEP and the thread list resolved, both kept); server restarted from that branch.

## 2026-12-21 (working mark on tabs)
- Robert likes the ↳ and ✓ marks and asked for a symbol or animation while a tab is working.
- Built `tab_marks.py`, a server thread: "⟳ " goes in front of the title while the agent works, and comes off when the turn ends or it needs him. Within about 3 s. `cmux()` strips the mark from every tree it returns, and `spinoff_role.py` and the action-rail sidebar strip it too, so names stay clean.
- Not animated: cmux's own tab spinner is only wired to browser tabs (`isLoading` in `Workspace.swift`), a rename takes about 1.1 s, and each one adds a line to the event log the map reads statuses from.
- Status source is `program_status.changed`, not hook events: hooks left finished tabs as "working" after a late SubagentStop ("MAIN: Ask the system" was one). The map's own `status()` still uses hooks.
- Verified live with a throwaway session (on at start, off at end); `evals/test_tab_marks.py` covers mid-turn renames and log rotation. Not tested: Esc mid-turn, a cmux relaunch.
- Undo: remove the `tab_marks` thread line in `server.py`, restart the server, and rename any tab still marked.
- Later the same day: Robert found "⟳" too small. Now "🔄", about twice the size at the same tab font; the title is plain text, so one character cannot get its own size.
- Then Robert asked for colored marks: finished spin-off "✅" (was "✓"), open spin-off "🌱" (was "↳"), in the titles, status line, skill text and left rail. While working, 🔄 goes in front of either one. `tab_marks.py` updates old marks it finds, because saved titles of closed tabs still carry them.
- Then "🚨" for tabs that need him. Only while a session is stopped on a question or permission prompt. A finished reply that asks something gets none: 24 sessions had one open that night, so the alarm would sit on most tabs. The Overworld list covers those.
- Robert then picked "🧵" for spin-offs over "🌱". Old 🌱 titles update themselves the same way.

## 2026-12-22 (Branches: dot-and-branch view, experiment)
- Robert asked to try a dot per heading with sessions and spin-offs branching off it. Built `proto/branches.html`, linked as "Branches" in the header of the list and `proto/` views. Two layouts on live data: Tree (folder > workspace > session > spin-off, left to right) and Burst (folder dot in the middle, sessions on both sides, workspace names on hover only).
- A session that needs him opens the shared answer panel; any other click opens its tab. Plain shells are left out. A spin-off whose recorded link went stale (cmux restart) hangs from its workspace's MAIN tab.
- Checked on the stubbed test server: 36 sessions, both layouts, light and dark, panel open, no sideways scroll, both click paths. Not tested: a real reply or tab jump from this view.
- `/` is still the list. Open: Robert picks Tree, Burst or neither. Recommended: Tree, replacing `/classic` as the map.
- Same day: Robert likes Burst (all visible without scrolling) and Tree's traces. Merged into one view in `proto/branches.html`; the two-layout switch is gone. Folder dots sit in the middle, curved lines run through named workspaces to sessions on both sides. It uses the fewest columns that fit the window, shrinking to 80% at most. No scroll with 36 sessions at 1480x950 (panel open or shut) and 1720x1250. Open: whether it replaces `/classic` as the map; the map also has drag, rename, close and auto-name, which this view lacks.
- Same day: Robert wants the map's side pane in Branches. Any click now docks the session beside the map (`/api/dock`, as in Galaxy); the bar shows "Send back" and "Go to session" (undock, then focus it in its home workspace). The answer panel no longer opens on click, only with `n`. Below 760px per block, workspace names go back to hover only; shrink limit is now 70%. Checked at 740x1200 with simulated docking: open, two quick clicks (last wins), send back, go to, a failed open. Not yet run on a real session.

## 2026-12-22 (capture guide)
- `TRY-CAPTURE.md` on main updated for current behavior: set `FOLDERS` before the first server start (the server builds the sidebar and parks idle workspaces), the agent island menu bar item (ctrl+alt+cmd+I, how to turn it off), Cmd+V screenshots, current chip labels. Alert texts checked against main.
- claude-setups holds a snapshot at `setups/robertmnyborg/files/overworld` (newer server.py than main, no guide). Install source for others stays this repo's main.

## 2026-12-22 (renaming a tab after it moved)
- A moved tab keeps its old workspace id in the environment, so `cmux rename-tab --surface` alone fails with "Tab not found". The capture filing step and PR naming text now say to pass `--workspace`, and `spinoff.sh` passes it for rename, send and focus (commit 542ed62, PR #39 branch; server restarted on it).
- Checked with a real spin-off from a moved tab (the child was named and its command typed). Not checked: a new capture tab filing itself with the new text.

## 2026-12-24 (moved to cmux 2.0, branch feat/cmux-2)
- All cmux calls go through `~/Projects/cmux-addons/bin/cmux-compat`, which takes the 0.65 commands and runs the 2.0 ones. Tab ids are now `term_...`, workspace ids `ws_...`; the tab's own id is `$CMUX_TUI_TERMINAL_ID` (2.0 does not set `CMUX_SURFACE_ID`).
- 2.0 no longer writes `~/.cmuxterm`. `cmux2.py` rebuilds the session and state records in `~/.overworld/cmux2` every 3 s from Claude Code's `~/.claude/sessions`, the tab id each process carries, and cmux's agent states. Saved ids were carried over once with `cmux2.py migrate` (backups: `~/.overworld/*.bak-cmux2-*`).
- Status marks go only on tabs with a set name; marking an unnamed tab would freeze its automatic title.
- `~/bin/claude-home` starts Claude through cmux 2.0's launcher, which adds the hooks that deliver messages between tabs. Sessions resumed before 15:47 on 2026-12-24 lack them until restarted.
- cmux 2.0 queues a spin-off's report until MAIN's next prompt, and holds it for a person's approval when MAIN is in another workspace. `spinoff_role.py` says which happened.
- Check before a server change: `CMUX_COMPAT_DRY=<file>` logs every change instead of making it.
- Not tested live: dock and focus (they move Robert's focus), capture, park, resume.

- 2026-12-24 (evening): dock, send back, focus, capture, park and resume tested live on cmux 2.0 with throwaway tabs. Fixed send back: cmux 2.0 closes a workspace when its only tab leaves, so send back now makes it again with its name and folder (was: dropped in Scratch).
- 2026-12-24 20:15: `tab_icons.py` gives Claude tabs color icons (orange Claude, 🧵, ✅, with 🔄 / 🚨 badges) because cmux 2.0 turns emojis in names gray. Runs in the `tab_marks` thread; server restarted on it. Details and undo: `~/Projects/cmux-addons/CONTEXT.md`.

- 2026-12-24 20:25: 🔄 / 🚨 are no longer put in tab names (cmux 2.0 drew 🔄 as a blank square). They show only as a badge on the tab icon; `tab_marks.py` cleans names that still have one.

## 2026-12-24 (phone: the left rail on `/m`)
- Done means: `/m` at 390x844 shows what waits first, then folders > workspaces > sessions with color marks, and tapping a session opens it in the cmux iPhone app.
- The iPhone app cannot run cmux extensions, so the rail is a page: open the "Phone" tab (`http://localhost:7717/m`) in the Overworld workspace in the app. No Tailscale.
- `rail.py` builds `/api/rail` with the desktop rail's order, folders and state rules (action-rail `src/main.ts`); change both together. Each row is a real `cmux://tab/<tab_ id>` link: the app ignores a script that changes the address.
- `mobile.html` has two views: Sessions (the rail) and Answer (the open questions with chips, as before; each card title also opens its tab). Their counts differ on purpose: Sessions counts tabs stopped on input or finished and unread, as on the desktop; Answer counts every open question. The old read-only "Everything else" list is gone, the rail replaces it.
- Differs from the desktop rail: every session shows, not only those in the open workspace; folding a folder on the phone stays on the phone.
- Checked: `evals/test_rail.py`; on live data all 48 rows link to their own tab, page width 390, no row under 44px, light and dark. Screenshots in `.shots/rail-0*.png` (local). Live server restarted.
- Not checked: the real iPhone. Waits on Robert: open the Phone tab in the app and tap a row. Also not checked: push alerts when a session needs him.
- 2026-12-24 20:50: marks moved out of tab names into the tab icon (`tab_roles.py`, `tab_icons.py`); scripts still see "🧵 " / "✅ " through cmux-compat and `cmux2.snapshot()`. `/m` rows read model icon, status, kind, name. Layout and limits: `~/Projects/cmux-addons/CONTEXT.md`.

## 2026-12-25 (feat/cmux-2 merged: PR #44, which also closed #39)
- Fixed: a tab whose agent exited mid-task kept its working icon when a new agent started there. `cmux2.py` now logs the exit (`evals/test_cmux2.py`).
- This repo is public: keep names, Slack links and customer details out of CONTEXT.md. One such line was removed from the branch before its first push.
- The branch also carries PR #39 (resume files itself out of Scratch, cothread goes to its owning tab).
- Live server restarted on the merged code. Not checked: a parked session filing itself out of Scratch on resume (the reason #39 was held open), and a tap on the real iPhone (waits on Robert). The second-model review returned no output on two tries.

## 2026-12-25 (phone: sessions open inside the page)
- Robert tapped sessions on the phone and they opened on the Mac. Cause: the cmux app showed both Overworld tabs as a picture streamed from a browser on the Mac (`cmux-remote-browser-host --url ...`), so taps ran there: the map docked the session, and `cmux://` links would open on the Mac too. The 2026-12-24 note that the phone loads `localhost` itself did not hold on the real phone; why it streams is not known.
- `/m` rows now open the session in the page, with a reply box and a way back. Works streamed or loaded by the phone. The app's own Back goes to its workspace list, and it ignores `cmux://` links inside sessions, so there was no short way back from a real tab.
- The first Overworld tab is still the desktop map: a tap there opens on the Mac. On the phone, use the "Phone" tab.
- Checked: `evals/phone_walk.mjs` at 390x844 (list, open, reply, back to the same place), all 46 sessions load. Waits on Robert: the same on the real iPhone.
- 2026-12-25: PR #45 (branch `feat/phone-session`) is open and live on 7717 from this checkout. The second-model review found 7 bugs, all fixed; a real reply reached a throwaway session and its answer came back. Open: merge #45 once Robert says tapping, replying and going back work on the real iPhone. Not built: answering a menu or permission from the phone page.
- 2026-12-25 12:25: on the phone the page said it cannot be reached. The server was fine; the Phone tab's streamed browser had left the page at 12:10 and no longer called the server (likely an error page after a tap on an old `cmux://` link; not seen directly). `cmux browser reload` on the Mac does not reach that copy: replace the tab. The page no longer has `cmux://` links unless the phone loads it itself. Waits on Robert: open the new Phone tab.
- 2026-12-25: Robert wants Branches on the phone too. `/m` has a third view, Branches: folder > workspace > session > spin-off on one side of the trunk, 44px rows, "needs you" = an open question as on the desktop map; a tap opens the session in the page and the way back returns to the same spot. Checked with `evals/phone_walk.mjs`. Waits on Robert: a look on the real iPhone, then merge PR #45.
- 2026-12-25: Robert's phone loads `/m` itself now (not streamed). cmux insets the page under its own bars (top 117, bottom 90 points on this phone), which doubled the header's top space and hid the reply box and, at the end of a conversation, the header. Now the page is still and only `#page` scrolls, sized between those bars. Reproduced and checked in a Mac Catalyst copy of cmux's web view with the same insets; the keyboard and the real phone are not checked. Waits on Robert: a look on the phone, then merge PR #45.
- 2026-12-25: Phone page checked on Robert's real iPhone through iPhone Mirroring: layout, Sessions, Branches, scrolling, opening a session, and a typed reply answered by a throwaway session. That found one more bug, fixed: opening the reply box slid the header up behind cmux's top bar. Not checked: the on-screen keyboard (Mirroring only shows a hardware keyboard bar). Waits on Robert: tap Reply with the phone in hand, then merge PR #45.
- 2026-12-25: PR #45 merged on Robert's word, given after being asked to check on the phone that the header and reply box stay visible above the on-screen keyboard. Nothing is waiting on Robert. Still not built: answering a menu or permission from the phone page.
- How to check phone changes, in order: `evals/page_walk.mjs` (was `phone_walk.mjs`); `evals/cmux_webview/run.sh` (Mac copy of cmux's web view with its bars); then the real phone through iPhone Mirroring.

## 2026-12-25 (design review of every screen; prototype, nothing live changed)
- Robert asked why the Branches tab had so much empty space and whether the whole Overworld had been reviewed. Cause: the cmux tab made for his iPhone (`/m`) sits in the Overworld workspace beside the Mac's Branches tab, and `/m` has no wide layout.
- Scored table and ranked fixes: `plans/design-review-2026-12-25.html` (37 of 62 tested interactions fail). Top two: `/m` Sessions says 1 needs him while Answer says 26; the `d` key on the List messages a session at once with no undo.
- Prototype: `proto/one.html` on branch `proto/design-review`, one page for phone, half window and full window. Name opens the session beside the map (his 12-22 choice, kept); the question under it opens an answer box in place; sends wait 5 seconds with Undo and are refused if the session replied again. No ages on rows: he had them taken off the left rail as not useful.
- Play it on the stubbed copy: `python3 evals/test_server.py 7722`, then `/proto/one.html`. Sends and docking do nothing there.
- `view-log.jsonl` has no `verb` row: no answer from the shared answer panel is on record. Watch this after any launch.
- Not checked: cmux's own browser engine, the real iPhone, real docking. `/m`'s fixes for cmux's bars must be carried over if this page replaces it.
- Waits on Robert: whether this page replaces `/m` and Branches.
- Independent user tests of `proto/one.html` (6 runs; the third and the last passed) found bugs the scripted checks missed: `z` leaking into the draft, undo cancelling an earlier Tomorrow, a second send losing its Undo. All fixed. Left as is: folders regroup when the column count changes, tables show as raw text, a put-away question is hidden in the Needs you view.

## 2026-12-26 (one page replaces the phone page and Branches)
- Robert's pick: "replace both". `proto/branches.html` is now that page; `/m` serves the same file. `mobile.html`, the old Branches map and `proto/one.html` are gone.
- On the Mac a click docks the real tab beside the map, with Send back and Go to session in a strip. On a phone, or in a window never wider than 560 px, the session opens inside the page. The phone fixes for cmux's bars were carried over.
- New on the server: `/api/send` takes `ask`, the question being answered, and refuses if the session has replied again. A docked session keeps its place in `/api/rail` and `/api/state`, also when cmux closed its workspace because it was the only tab.
- Leaving the app or closing the page within the 5 seconds sends the reply at once: a phone stops the page's clock.
- Checked: `evals/page_walk.mjs`, `evals/cmux_webview/run.sh`, and a real dock, reply and send back on a throwaway session. Not checked: Robert's real iPhone.
- Branch `proto/branch-motion` was drawn on the old Branches page and has to be redone on this one.
- 2026-12-26: merged as PR #46 and live on 7717 (server restarted, both cmux tabs reloaded: 43 sessions, 5 need him). `cmux browser <browser id> reload` does not reach a tab the app hosts; use the tab id. Waits on Robert: a look on his real iPhone.

## 2026-12-26 (motion on Branches, redone on the new page; live)
- Robert's picks: a pulse for questions under a day old and a different look for older ones; packets for everything, tool calls included.
- Older than a day = an orange ring and a still orange branch, regular weight. No age on the row: he had ages taken off the rail as not useful. The age is the last turn's time; a question without one counts as old, because cmux's own time resets when it restarts.
- Packets are real transcript events, never a loop (`traffic.py`). They run between a session and its folder. A spin-off's dashed line means the session it came from, so only messages between those two use it.
- Messages are read on the receiving side, which proves they arrived and covers renamed tabs and cmux agent messages.
- Measured 2026-12-25: 19 to 35 open questions over 7 days, a median of 6 under a day old (max 19); about 130 messages between sessions in 14 days.
- The first prototype, on the old page, is on branch `proto/branch-motion`.
- 2026-12-26: Robert picked the still ring for questions over a day old. Merged as PR #48 and live on 7717 (server restarted, open cmux tabs reloaded). Second-model review: 5 bugs fixed, 2 findings dropped. Checked on the live page: real tool packets both ways, the one fresh question pulses, the 3 older ones hold still, nothing moves under reduced motion, no page errors. The playable copy is stopped and its script deleted. Not checked: Robert's real iPhone. Antigravity sessions show no packets.
- 2026-12-26: tested with real messages to and from a throwaway session. Two bugs found and fixed, both live. PR #50: a message that arrives while a session is working is recorded as an `attachment` (`queued_command`), which the reader skipped; 39 of 165 messages over 14 days. PR #51: such a message is stamped when queued but written when taken in, over 15 seconds later in 17 of 42 cases, so its line was drawn without a packet. The second-model review failed to run on both.
- Testing this: watch with one page open at a time. Chrome marks the other page hidden, and a hidden page pauses on purpose. Calls sent in one batch count as one step, so a reply is taken in only after the whole batch.
- Real iPhone, 2026-12-26, page loaded by the phone itself, Needs you view: new questions pulse, the over-a-day ring stays still, tool packets run both ways and a reply packet leaves. Filmed through iPhone Mirroring with `screencapture -l<window id>`, about 5 frames a second. Not seen there: the line between two messaging sessions, because the sender's row is hidden in that view. Nothing waits on Robert.

## 2026-12-26 (the one page on Robert's real iPhone)
- Robert asked for the phone check to be done through iPhone Mirroring, now and for any phone work.
- cmux's iPhone app has two ways to show a browser tab. By default the phone loads it. The laptop button at the bottom right switches that tab to a browser on the Mac and streams the picture (a keyboard button then takes its place). The Phone tab was in the second mode, which reports a Mac user agent with a 393 point wide screen. This is why it sometimes streamed on 2026-12-25.
- Fixed: the page knows the phone by its screen size in that mode; Reply keeps the newest message in view; the header stays whole with Reply open.
- Checked on the iPhone against the stubbed copy, both modes: the map, opening a session and Back, and Reply focus when the phone loads the page itself. Not checked: the soft keyboard (Mirroring shows only a hardware keyboard bar). The second-model review failed twice.
- 2026-12-26: PR #54 (every server answer is `Cache-Control: no-store`) rested on a wrong finding. The "old" page on the phone was another session's prototype tab with frozen data; the phone had jumped to it when it opened on the Mac. The live phone page was up to date all along. The header is harmless and stays.
- Fixed after that, all seen on the iPhone: the Undo bar slid under cmux's address row once a keyboard had been up; cmux's floating laptop button covered Undo, so a tap there moved the tab to the Mac; an opened question hid its Send row.
- Checked on the iPhone: Dismiss, Undo and Bring back on the stubbed copy; a real answer button on the live page reached a throwaway session. Typing needs full screen control in Mirroring, so a typed reply was not sent on this version.
- Known: when a session opens or closes, the rows below it move, and a tap can land on the wrong row.

## 2026-12-26 (goal note and Close on an opened session; live)
- An opened session shows its goal, whether it is done (or what is left and who it waits on), and Close: in the strip on the Mac, under the name on a phone. `/api/goal`, `/api/close-session`.
- Goal source, tested on 16 real sessions: the brief for a spin-off, otherwise a model reading all the asks. The first request and the work item's goal were both out of date once work moved on. Two runs gave the same verdict on all 16, and no "done" was wrong on reading the conversations.
- "Done" needs three votes out of three, each quoting words that are really in a reply, and no open question on the map. Otherwise "Not done" or "Can't tell".
- Notes are worked out when a session is opened (3 to 10 seconds), and ahead of time once it has been quiet for 10 minutes. Kept in `~/.overworld/goals.json`.
- Close waits 5 seconds with Undo on the row. It asks first when the session is working, has an open question or has spin-offs. The server checks again and refuses if that changed. The conversation stays on disk.
- Checked: `evals/test_goal.py`, `evals/page_walk.mjs`, a real dock, note, Undo and close on throwaway sessions. On the real iPhone (through iPhone Mirroring, live page): the note, Close, and Undo tapped in time.
- Seen, not changed: the older Map page's x does not close a tab with a running agent on cmux 2.0 (it sends no --force); with the server down at first load, a narrow Branches window shows an empty message.
- 2026-12-26: Robert said yes. Merged as PR #57 and live on 7717 (server restarted, both cmux tabs reloaded). Nothing waits on Robert.
