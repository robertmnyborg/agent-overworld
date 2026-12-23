#!/bin/zsh
# Open a child Claude session in a new tab next to the current one and record the parent->child edge.
# Usage: spinoff.sh "<tab title>" <handoff-brief.md> [--focus]
set -euo pipefail
export CMUX_QUIET=1
title=$1 brief=${2:A} focus=${3:-}
[[ -f "$brief" ]] || { echo "brief not found: $brief" >&2; exit 1; }
: "${CMUX_SURFACE_ID:?run inside a cmux terminal}"

# caller is null after the tab was moved to another workspace; stop instead of guessing a pane.
pane=$(cmux --json identify | python3 -c 'import sys,json; c=json.load(sys.stdin)["caller"]; print(c["pane_ref"] if c else "")')
ws=${SPINOFF_WORKSPACE:-$CMUX_WORKSPACE_ID}
# Moved tab: find the pane that lists this tab's surface id (retro sweep 2026-12-05: 9 of 22
# spinoffs hit caller null and the agent looked the pane up by hand with these same commands).
if [[ -z "$pane" && -z "${SPINOFF_PANE:-}" ]]; then
  wss=( $( { cmux list-workspaces 2>/dev/null || true; } | grep -o 'workspace:[0-9]*' ) $CMUX_WORKSPACE_ID )
  for w in ${(u)wss}; do
    for p in $( { cmux list-panes --workspace "$w" 2>/dev/null || true; } | grep -o 'pane:[0-9]*'); do
      if { cmux --id-format uuids list-pane-surfaces --workspace "$w" --pane "$p" 2>/dev/null || true; } | grep -qi "$CMUX_SURFACE_ID"; then
        pane=$p ws=$w; break 2
      fi
    done
  done
fi
[[ -n "$pane" ]] || { echo "cmux cannot resolve this tab's pane (moved tab?). Pass it: SPINOFF_PANE=pane:N SPINOFF_WORKSPACE=workspace:N" >&2; [[ -n "${SPINOFF_PANE:-}" ]] || exit 1; pane=$SPINOFF_PANE; }
cwd=$PWD
# An empty child id makes rename/send hit whatever tab cmux defaults to, so abort on it.
child=$(cmux --id-format uuids new-surface --type terminal --workspace "$ws" --pane "$pane" --working-directory "$cwd" \
  | awk '/^OK/{print $2}')
[[ -n "$child" ]] || { echo "new-surface failed; nothing renamed or sent" >&2; exit 1; }
cmux rename-tab --workspace "$ws" --surface "$child" "$title" >/dev/null
# A session id chosen here lets the MAIN/spin-off link survive a cmux relaunch, which changes tab ids.
sid=$(uuidgen | tr 'A-Z' 'a-z')
python3 "${0:A:h}/spinoff_role.py" register "$sid" "$child" "$title" "$brief"
cmux send --workspace "$ws" --surface "$child" "claude --session-id $sid \"Read $brief, then continue that thread from where it leaves off.\"\n" >/dev/null

mkdir -p ~/.overworld
python3 -c 'import json,sys,time; print(json.dumps({"parent": sys.argv[1], "child": sys.argv[2], "workspace": sys.argv[3], "title": sys.argv[4], "brief": sys.argv[5], "at": time.time()}))' \
  "$CMUX_SURFACE_ID" "$child" "$ws" "$title" "$brief" >> ~/.overworld/edges.jsonl

if [[ "$focus" == "--focus" ]]; then cmux focus-panel --workspace "$ws" --panel "$child" >/dev/null; fi
echo "spun off $child ($title)"
