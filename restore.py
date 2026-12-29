"""Reopen Claude sessions that a crash, a kill or a restart ended, in their own tabs, and keep restarts from flagging tabs.

cmux resumes sessions itself, but not one that got to say goodbye: a killed Claude reports its end, cmux then drops its record, and
the tab comes back as a bare shell (2026-12-28: 56 sessions killed at once, 13 came back; 35 killed later, 1 came back).
cmux's ledger tells the two apart: a session Robert quits ends with "prompt_input_exit", a killed one with "other" or with no end at all.

A session cut off mid-task is told to carry on. A restored tab gets no new notice; one it already had stays.
agy sessions are left to cmux: the ledger does not say when they end.
"""
import json, re, shlex, subprocess, time
from datetime import datetime
from pathlib import Path

import cmux2

LEDGER = Path.home() / ".cmux" / "sessions"
LAUNCH = str(Path.home() / "bin" / "claude-home")
CONTINUE = ("A crash or restart cut you off mid-task and this session was reopened automatically. Continue where you left off. "
            "First check which of the interrupted steps finished, so nothing runs twice.")
EVERY = 15  # seconds between looks
GRACE = 30  # seconds a tab sits at its prompt first, so cmux's own resume goes ahead
BATCH = 5  # sessions started per look
TRIES, WITHIN = 6, 1800  # a session that dies again after this many starts in this many seconds waits; three crashes in 35 minutes is real (2026-12-28)
AFTER_TURN = 60  # a "done" notice this long after the last turn comes from a restart, not from a reply
RESUMED = re.compile(r"^\S+ resumed$")
REPEATED = "claude-code is done"  # cmux sends it again for finished sessions each time it relaunches


def ledger():
    out = []
    for f in LEDGER.glob("*.jsonl"):
        for l in f.read_text().splitlines():
            try:
                out.append(json.loads(l))
            except json.JSONDecodeError:
                pass  # still being written, or two writes that ran together; one lost line must not stop every restore
    return sorted(out, key=lambda e: e["at_ms"])


def lost(events, snap, running, now):
    """[(tab, start event)] for each tab at a bare prompt whose last session did not end by Robert's hand."""
    last, final, start = {}, {}, {}  # by tab, then by session
    for e in events:
        tab = (e.get("cmux") or {}).get("terminal")
        if not tab or e.get("harness") != "claude" or not e.get("interactive") or e["event"] not in ("start", "end"):
            continue  # a tab also logs the background Claude calls its scripts make
        last[tab] = final[e["session"]] = e
        if e["event"] == "start":
            if e.get("reason") != "compact":  # that one names the folder it had moved to, where Claude can't find it
                start[e["session"]] = e
    shown = {t["content_id"] for t in snap["tabs"]}
    out = []
    for t in snap["terminals"]:
        e, extra = last.get(t["id"]), t.get("extra") or {}
        prompt = extra.get("prompt")
        if not e or t["id"] not in shown or not prompt or now - int(prompt["since_ms"]) / 1000 < GRACE:
            continue
        if final[e["session"]] is not e or e["event"] == "end" and e.get("reason") != "other":
            continue  # it went on in another tab, or Robert quit it
        s = start.get(e["session"])
        if s and e["session"] not in running:
            out.append((t["id"], s))
    return out


def stale_notices(notices, sessions):
    """Unread notices that a restart caused, on open sessions that need nothing."""
    out = []
    for n in notices:
        s = sessions.get(n.get("terminal_id"))
        if not n["unread"] or not s or s["status"] == "shell" or s["needs"]:
            continue
        turn = s["turn_at"] and datetime.fromisoformat(s["turn_at"].replace("Z", "+00:00")).timestamp()
        if RESUMED.match(n["title"]) or n["title"] == REPEATED and turn and int(n["created_at_ms"]) / 1000 - turn > AFTER_TURN:
            out.append(n["id"])
    return out


def cli(*args):
    out = subprocess.run([cmux2.CLI, *args], capture_output=True, text=True, timeout=30)
    if out.returncode:
        raise RuntimeError(f"cmux {' '.join(args[:3])}: {out.stderr.strip()[:200]}")
    return out.stdout


def typing(tab):
    """Is there half-typed text at its prompt? Only this call knows, not the snapshot."""
    x = json.loads(cli("--json", "terminal", tab, "show")).get("extra") or {}
    # after a hard kill `typed` still tells of the input the dead session got, so the input must be newer than the prompt
    return bool(x.get("typed") and x.get("prompt") and int((x.get("last_input") or {}).get("at_ms", 0)) > int(x["prompt"]["since_ms"]))


def has_turn(transcript):
    """Was anything ever said in it? Claude refuses to resume an empty session."""
    if not transcript or not Path(transcript).is_file():
        return False
    with open(transcript, "rb") as f:
        return any(b'"type":"assistant"' in l for l in f)


class Restore:
    def __init__(self, state, last_reply):
        self.state, self.last_reply = state, last_reply  # from server.py: the map, and (text, time, role, full) of a transcript's last turn
        self.typed = {}  # session -> times it was started here

    def reopen(self, snap, now):
        ready = []
        for tab, s in lost(ledger(), snap, cmux2.claude_sessions(), now):
            recent = [t for t in self.typed.get(s["session"], []) if now - t < WITHIN]
            if len(recent) < TRIES and not (recent and now - recent[-1] < GRACE) and has_turn(s.get("transcript")):  # just typed: still starting
                ready.append((tab, s, recent))
        for tab, s, recent in ready[:BATCH]:
            if typing(tab):
                continue
            cut = self.last_reply(s["transcript"])[2] in ("tool_use", "user")
            self.typed[s["session"]] = [*recent, now]
            cli("terminal", tab, "write", "--text", f"cd {shlex.quote(s['cwd'])}; {shlex.quote(LAUNCH)} --resume {s['session']}{' ' + shlex.quote(CONTINUE) if cut else ''}\r")
            print(f"{time.strftime('%H:%M:%S')} restored {s['session']} in {tab}{' (was mid-task, told to continue)' if cut else ''}", flush=True)

    def run(self):
        while True:
            try:
                now, snap = time.time(), cmux2.snapshot()
                self.reopen(snap, now)
                if any(n["unread"] for n in snap["notifications"]):
                    for i in stale_notices(snap["notifications"], {s["id"]: s for r in self.state()["regions"] for s in r["sessions"]}):
                        cli("notification", "clear", "--notification", i)
            except Exception as e:  # the thread must outlive one bad pass; the next one retries
                print(f"{time.strftime('%H:%M:%S')} restore failed: {e!r}"[:400], flush=True)
            time.sleep(EVERY)
