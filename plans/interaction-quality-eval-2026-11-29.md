# Rings view vs `~/.claude/interaction-quality.md`, 2026-11-29

Scope: the live default view (`/` = `proto/rings.html` + `proto/common.js`). Classic map not reviewed.
Method: code read, read-only test server on :7718 (POSTs stubbed) in automation Chrome at 1440x900 and 900x900,
`~/.overworld/view-log.jsonl`, and timing of the live GET endpoints. Screenshots: `.shots/iq-*.png`.

## Usage evidence
- view-log (all time, 20 events): 6 page opens, 10 distance-mode switches, 3 panel opens, **0 verbs** (Reply, Do it yourself, Block, Dismiss).
- asks waiting over 24h: 18 on 11-27, 5 now. The queue drained without a single verb on the map, so asks get cleared somewhere else (in the tabs, most likely).

## Fix (ranked)
| # | Principle | Finding | Evidence | Fix |
|---|---|---|---|---|
| 1 | 3 tooltips with shortcut, 4 keyboard first | Verb buttons promise keys r / d / b / x / o in their tooltips. None are bound | `common.js:528` sets `title`; the only keydown handler (`common.js:567-571`) handles Esc and n | Bind the five keys while the panel is open; tooltip reads "Reply (r)" |
| 2 | 3 pickers open focused | Opening an ask (click or n) leaves focus on the page, so replying needs a mouse click | `paintPanel` never focuses | Focus the first ask's reply box on open |
| 3 | 4 no wait after an action | Dismiss / Block / Reply wait for the POST, then the blip leaves only after a 600ms timer plus a full reload (slowest call `/api/galaxy` 0.73s live) | `common.js:508`; curl timings | Remove the ask locally at once, re-render, roll back with an error on failure |
| 4 | 1 the product has an opinion | Lanes was picked, but the page still shows 4 distance modes, 2 layouts, "Simulate burst" and 5 prototype links. Usage is mode switching (10), not clearing (0) | `rings.html:41-42`, `common.js:416-422`; view-log | Keep Lanes and One scope. Move the rest behind one "View" menu; drop Simulate burst and the A/B/C links |
| 5 | 3 details | At 900px (a documented operating width) the scope shrinks to ~160px radius because 520px is reserved for labels; ask labels collide with ring labels; "Classic map" is clipped | `rings.html:152`; `.shots/iq-burst-1440.png` (taken at 900) | Scale the label reserve with width; hide inner ring labels when R is small |
| 6 | 3 details | At 1440px the top goal label ("Equip Sales Reps To Win 0 need yo…") runs under the Distance toolbar | `.shots/iq-rings-1440.png`; `declutter()` ignores the toolbars | Count the toolbars as label obstacles |
| 7 | 7 agent states | The map shows needs you / working / open, never "done since you last looked" | backlog #12 still open | Mark sessions that finished since the last visit |
| 8 | 5 animate with a purpose | A cleared ask vanishes on the next poll with no sign of where it went | code | One short shrink-out of the cleared blip and the header count tick. Nothing else |
| 9 | 3 details | Burst blips are dead clicks: `findTask` searches the real data, not the burst copy | `common.js:455` | Moot if #4 removes Simulate burst |

## Passes
- Opinionated verbs: Do it yourself and Block time push asks off Robert's plate instead of only replying (principle 1).
- One metric in the header with its goal line and daily change.
- Undo on Dismiss and Block; two-click arming on option chips.
- No decorative animation; reduced motion respected; tabular numerals on ages and ring labels.
- Fast: first blips at 118-248ms on the test server; one full SVG repaint ~1ms.
- Blip hover cards appear at once, which suits a map you scan.

## Recommendation
One small PR for #1-#4: it makes the four verbs usable from the keyboard and drops the options nobody needs daily. #5-#9 after view-log shows the verbs in use.

## Shipped 2026-11-29
All nine fixed on branch `feat/interaction-quality` (#9 by removing Simulate burst). Check: `evals/interaction_quality.mjs`.
