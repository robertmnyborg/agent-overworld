#!/usr/bin/env python3
"""cmux 2.0 bridge: which Claude or agy session runs in which tab, and what it is doing.

cmux 0.65 wrote this to ~/.cmuxterm; 2.0 does not. This rebuilds the two files Overworld reads, in ~/.overworld/cmux2:
  claude-hook-sessions.json, antigravity-hook-sessions.json   session -> tab (surfaceId), pid, folder, transcript
  events.jsonl                                                one line per change of an agent's state
Sources: Claude Code's ~/.claude/sessions/<pid>.json, the tab id each process carries, and cmux's own agent states.

  cmux2.py migrate   one time: carry saved tab and workspace ids (threads, parked, edges, steps) over from 0.65
"""
import json, os, re, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

from tab_roles import icon_of, marked

HOME = Path.home()
COMPAT = os.environ.get("CMUX_BIN") or str(Path(__file__).resolve().parent / "cmux-compat")  # 0.65 commands on the 2.0 CLI
CLI = "/Applications/cmux NIGHTLY.app/Contents/Resources/bin/cmux"
DIR = Path(os.environ.get("OVERWORLD_CMUX_DIR", HOME / ".overworld" / "cmux2"))
OLD = HOME / ".cmuxterm"
EVERY = 3  # seconds between looks
MAX_LOG = 5_000_000
HOOK = {"working": "UserPromptSubmit", "blocked": "Notification"}  # 2.0 state -> the hook event 0.65 logged; anything else: Stop
_tab_of_pid = {}  # (pid, start time) -> tab id; a process never changes tabs' ids


def tab_of_pid(pid, started):
    if (pid, started) not in _tab_of_pid:
        env = subprocess.run(["ps", "-Eww", "-o", "command=", "-p", str(pid)], capture_output=True, text=True, timeout=10).stdout
        m = re.search(r"\bCMUX_TUI_TERMINAL_ID=(term_[0-9a-f]{32})", env)
        _tab_of_pid[pid, started] = m and m.group(1)
    return _tab_of_pid[pid, started]


def claude_sessions():
    """session id -> record in the 0.65 shape, for every interactive Claude running in a 2.0 tab."""
    out = {}
    for f in (HOME / ".claude" / "sessions").glob("*.json"):
        try:
            r = json.loads(f.read_text())
            os.kill(r["pid"], 0)
        except (OSError, ValueError, KeyError):
            continue  # exited, or being written
        if r.get("kind") != "interactive" or r.get("entrypoint") != "cli":
            continue
        tab = tab_of_pid(r["pid"], r.get("startedAt"))
        if not tab:
            continue
        files = list((HOME / ".claude" / "projects").glob(f"*/{r['sessionId']}.jsonl"))
        out[r["sessionId"]] = {"sessionId": r["sessionId"], "surfaceId": tab, "pid": r["pid"], "cwd": r.get("cwd"),
                               "transcriptPath": str(max(files, key=lambda p: p.stat().st_mtime)) if files else None,
                               "updatedAt": r.get("startedAt", 0) / 1000, "agentLifecycle": "idle"}
    return out


def agy_sessions(snapshot):
    """agy tabs name their conversation in the command; the old record holds the transcript path."""
    f = OLD / "antigravity-hook-sessions.json"
    old = json.loads(f.read_text()).get("sessions", {}) if f.exists() else {}
    pids = {a["terminal_id"]: int(a["source_session"].split(":")[1]) for a in snapshot["agents"]
            if a["extra"].get("agent") == "agy" and str(a.get("source_session")).startswith("pid:")}
    out = {}
    for t in snapshot["terminals"]:
        m = re.search(r"agy\b.*--conversation[ =]([0-9a-f-]{36})", t.get("title") or "")
        if m and t["id"] in pids:
            out[m.group(1)] = {**old.get(m.group(1), {"cwd": t["cwd"]}), "surfaceId": t["id"], "pid": pids[t["id"]]}
    return out


def snapshot(raw=False):
    """cmux's state. Tab names carry their 🧵 / ✅ unless raw (tab_roles.py)."""
    out = subprocess.run([CLI, "session", "snapshot", "--json"], capture_output=True, text=True, timeout=15)
    if out.returncode:
        raise RuntimeError(f"cmux snapshot: {out.stderr.strip()[:200]}")
    snap = json.loads(out.stdout)
    if not raw:
        for t in snap["tabs"]:
            t["name"] = marked(t["name"], icon_of(t))
    return snap


def write(name, data):
    tmp = DIR / f"{name}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(data))
    tmp.replace(DIR / name)


def sync(seen):
    """One look. `seen` is tab id -> state from the previous look; returns the new one."""
    snap = snapshot()
    write("claude-hook-sessions.json", {"sessions": claude_sessions()})
    write("antigravity-hook-sessions.json", {"sessions": agy_sessions(snap)})
    now = {a["terminal_id"]: a["state"] for a in snap["agents"] if a.get("terminal_id")}
    at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    lines = []
    for tab, state in [*now.items(), *((tab, "exited") for tab in seen if tab not in now)]:
        if state == seen.get(tab) or tab not in seen and state not in HOOK:
            continue  # unchanged, or idle since before this started
        lines.append({"name": f"agent.hook.{HOOK.get(state, 'Stop')}", "surface_id": tab, "occurred_at": at})
        lines.append({"name": "program_status.changed", "surface_id": tab, "occurred_at": at, "payload": {"records": [{"state": state}]}})
    log = DIR / "events.jsonl"
    if log.exists() and log.stat().st_size > MAX_LOG:
        log.replace(DIR / "events.jsonl.1")
    with log.open("a") as f:
        f.writelines(json.dumps(l) + "\n" for l in lines)
    return now


def start():
    """Fill the files once, so readers never see them missing."""
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "events.jsonl").unlink(missing_ok=True)  # states from an earlier run are stale
    (DIR / "events.jsonl.1").unlink(missing_ok=True)
    return sync({})


def run(seen):
    while True:
        time.sleep(EVERY)
        try:
            seen = sync(seen)
        except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as e:
            print(f"{time.strftime('%H:%M:%S')} cmux2 sync failed: {e!r}"[:300], flush=True)


def migrate():
    """Old id -> new id through the session that ran there, else (workspaces) through the name."""
    old = json.loads((OLD / "claude-hook-sessions.json").read_text())["sessions"]
    live = claude_sessions()
    snap = snapshot()
    ws_of_tab = {}
    pane_screen = {p["id"]: p["screen_id"] for p in snap["panes"]}
    screen_ws = {s["id"]: s["workspace_id"] for s in snap["screens"]}
    for t in snap["tabs"]:
        ws_of_tab[t["content_id"]] = screen_ws[pane_screen[t["pane_id"]]]
    ids = {}
    for sid, r in sorted(old.items(), key=lambda x: x[1].get("updatedAt") or 0):
        if sid in live:
            tab = live[sid]["surfaceId"]
            ids[r.get("surfaceId")] = tab
            if tab in ws_of_tab:
                ids[r.get("workspaceId")] = ws_of_tab[tab]
    ids.pop(None, None)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for name in ("threads.json", "parked.json", "edges.jsonl", "steps.json", "work.json"):
        f = HOME / ".overworld" / name
        if not f.exists():
            continue
        text = f.read_text()
        new = re.sub(r"[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}", lambda m: ids.get(m.group(0), m.group(0)), text)
        changed = sum(1 for i in ids if i in text)
        if new != text:
            f.with_name(f"{name}.bak-cmux2-{stamp}").write_text(text)
            f.write_text(new)
        print(f"{name}: {changed} ids carried over")


if __name__ == "__main__":
    migrate() if sys.argv[1:] == ["migrate"] else sys.exit(__doc__)
