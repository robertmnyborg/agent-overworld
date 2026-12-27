"""Open a finished ask as a normal Claude tab in the Scratch workspace: ask_tab.py <session id> <title> [--no-focus].
Prints the bundle id of cmux, so the caller can bring it forward."""
import json, os, re, subprocess, sys
from pathlib import Path

CMUX = os.environ.get("CMUX_BIN") or str(Path(__file__).resolve().parent.parent / "cmux-compat")


def cmux(*args):
    out = subprocess.run([CMUX, *args], capture_output=True, text=True, timeout=15, env={**os.environ, "CMUX_QUIET": "1"})
    if out.returncode:
        sys.exit(f"cmux {args[0]}: {(out.stderr or out.stdout).strip()[:250]}")
    return out.stdout


session, title = sys.argv[1], sys.argv[2]
focus = "false" if "--no-focus" in sys.argv else "true"
if not re.fullmatch(r"[0-9a-f-]{36}", session):
    sys.exit("not a session id")
tree = json.loads(cmux("--json", "--id-format", "both", "tree", "--all"))
scratch = next((ws for w in tree["windows"] for ws in w["workspaces"] if ws["title"] == "Scratch"), None)
if not scratch:
    sys.exit("no Scratch workspace: is the Overworld server running?")
out = cmux("--id-format", "uuids", "new-surface", "--workspace", scratch["id"], "--working-directory", str(Path.home()),
           "--command", f"claude --resume {session}", "--focus", focus)
surface = re.search(r"term_[0-9a-f]{32}", out)
if not surface:
    sys.exit(f"new-surface gave no tab id: {out[:200]}")
cmux("rename-tab", "--workspace", scratch["id"], "--surface", surface.group(0), "--", f"Ask: {title}")
print("com.cmuxterm.app.nightly" if os.path.exists("/Applications/cmux NIGHTLY.app") else "com.cmuxterm.app")
