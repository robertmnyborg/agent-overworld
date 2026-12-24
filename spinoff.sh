#!/bin/zsh
# Open a child Claude session in a new tab next to the current one and record the parent->child edge.
# Usage: spinoff.sh "<tab title>" <handoff-brief.md> [--focus]
set -euo pipefail
cmux=${CMUX_BIN:-$HOME/Projects/cmux-addons/bin/cmux-compat}
title=$1 brief=${2:A} focus=${3:-}
[[ -f "$brief" ]] || { echo "brief not found: $brief" >&2; exit 1; }
: "${CMUX_TUI_TERMINAL_ID:?run inside a cmux terminal}"

caller=$($cmux identify)
pane=$(jq -r .caller.pane_ref <<<"$caller") ws=$(jq -r .caller.workspace_ref <<<"$caller")
# An empty child id would make rename/send fail halfway, so abort on it.
child=$($cmux new-surface --type terminal --pane "$pane" --working-directory "$PWD" | awk '/^OK/{print $2}')
[[ -n "$child" ]] || { echo "new-surface failed; nothing renamed or sent" >&2; exit 1; }
# A session id chosen here lets the MAIN/spin-off link survive a cmux relaunch.
sid=$(uuidgen | tr 'A-Z' 'a-z')
python3 "${0:A:h}/spinoff_role.py" register "$sid" "$child" "$title" "$brief"
print -r -- "claude --session-id $sid ${(qq):-Read $brief, then continue that thread from where it leaves off.}" | $cmux paste --surface "$child" --submit - >/dev/null

mkdir -p ~/.overworld
python3 -c 'import json,sys,time; print(json.dumps({"parent": sys.argv[1], "child": sys.argv[2], "workspace": sys.argv[3], "title": sys.argv[4], "brief": sys.argv[5], "at": time.time()}))' \
  "$CMUX_TUI_TERMINAL_ID" "$child" "$ws" "$title" "$brief" >> ~/.overworld/edges.jsonl

if [[ "$focus" == "--focus" ]]; then $cmux focus-panel --panel "$child" >/dev/null; fi
echo "spun off $child ($title)"
