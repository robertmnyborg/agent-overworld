"""python3 evals/test_restore.py: killed sessions reopen once in their own tab, quit ones stay closed, restarts flag nothing."""
import sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import restore  # noqa: E402

NOW = 1_000_000


def ev(tab, session, event, reason, ago=600, pid=1, harness="claude", interactive=True):
    return {"cmux": {"terminal": tab}, "session": session, "event": event, "reason": reason, "at_ms": (NOW - ago) * 1000, "pid": pid,
            "harness": harness, "interactive": interactive, "cwd": "/w", "transcript": "x"}


def term(tab, prompt_ago=60, **extra):
    return {"id": tab, "extra": {"prompt": {"since_ms": str((NOW - prompt_ago) * 1000)} if prompt_ago else None, **extra}}


def found(events, *terms, running=(), tabs=None):
    snap = {"terminals": list(terms), "tabs": [{"content_id": t} for t in (tabs if tabs is not None else [x["id"] for x in terms])]}
    return [(t, s["session"]) for t, s in restore.lost(events, snap, running, NOW)]


start, killed = ev("t", "s", "start", "startup"), ev("t", "s", "end", "other", 100)
assert found([start, killed], term("t")) == [("t", "s")], "killed"
assert found([start], term("t")) == [("t", "s")], "power loss: no end at all"
assert found([start, ev("t", "s", "end", "prompt_input_exit")], term("t")) == [], "Robert quit it"
assert found([start, killed], term("t", 5)) == [], "cmux's own resume goes first"
assert found([start, killed], term("t", None)) == [], "a command is running"
assert found([start, killed, ev("u", "s", "start", "resume", 50), ev("u", "s", "end", "prompt_input_exit", 40)], term("t"), term("u")) == [], "it went on in another tab, where he quit it"
assert found([start, killed, ev("u", "s", "start", "resume", 50), ev("u", "s", "end", "other", 40)], term("t"), term("u")) == [("u", "s")], "one tab per session"
moved = {**ev("t", "s", "start", "compact", 200), "cwd": "/elsewhere"}
assert [s["cwd"] for _, s in restore.lost([start, moved, killed], {"terminals": [term("t")], "tabs": [{"content_id": "t"}]}, (), NOW)] == ["/w"]
assert found([start, killed], term("t"), running={"s"}) == [], "open in another tab"
assert found([start, killed], term("t"), tabs=[]) == [], "its tab is closed"
helper = [ev("t", "h", e, r, 90, interactive=False) for e, r in (("start", "startup"), ("end", "other"))]
assert found([start, *helper], term("t")) == [("t", "s")], "a background call is not the tab's session"
assert found([{**start, "cmux": None}, start, killed], term("t"), {"id": "bare"}) == [("t", "s")], "records with no tab or no details"

TURN = "1970-01-12T13:46:40Z"  # NOW


def note(title, after, tab="t", unread=True):
    return {"id": f"{title}@{after}", "title": title, "terminal_id": tab, "unread": unread, "created_at_ms": str((NOW + after) * 1000)}


def cleared(n, status="done", needs=False):
    return bool(restore.stale_notices([n], {"t": {"status": status, "needs": needs, "turn_at": TURN}}))


assert cleared(note("claude resumed", 500)) and cleared(note("claude-code is done", 500))
assert restore.stale_notices([note("agy resumed", 500)], {"t": {"status": "done", "needs": False, "turn_at": None}}), "no transcript to read"
assert not cleared(note("claude resumed", 500), needs=True), "its last reply asks something"
assert not cleared(note("claude-code is done", 3)), "a reply just finished"
assert not cleared(note("Claude finished", 500)) and not cleared(note("YouTube needs sign-in", 500)), "real notices stay"
assert not cleared(note("claude resumed", 500, tab="other")) and not cleared(note("claude resumed", 500), status="shell")

# one pass: five at a time, no second start while the first is still coming up, a mid-task one carries on, an empty one is left alone
calls = []
drafts = {"t2"}


def cli(*a):
    if a[-1] == "show":
        return '{"extra": {"typed": true, "prompt": {"since_ms": "50"}, "last_input": {"at_ms": "%d"}}}' % (60 if a[2] in drafts else 40)
    calls.append(a)


restore.cli = cli
restore.cmux2.claude_sessions = dict
said, empty = tempfile.NamedTemporaryFile(delete=False), tempfile.NamedTemporaryFile(delete=False)
said.write(b'{"type":"assistant"}\n'); said.close()
read, restore.ledger = restore.ledger, lambda: [{**ev(f"t{i}", f"s{i}", e, r), "transcript": empty.name if i == 0 else said.name} for i in range(8) for e, r in (("start", "startup"), ("end", "other"))]
snap = {"terminals": [term(f"t{i}") for i in range(8)], "tabs": [{"content_id": f"t{i}"} for i in range(8)]}
r = restore.Restore(None, lambda path: ("", None, "tool_use", ""))
r.reopen(snap, NOW)
assert [c[1] for c in calls if c[0] == "terminal"] == ["t1", "t3", "t4", "t5"], calls  # t2 has half-typed text
assert all(restore.CONTINUE in c[-1] for c in calls), calls
calls.clear()
restore.Restore(None, lambda path: ("", None, "assistant", "")).reopen(snap, NOW)
assert calls and not any(restore.CONTINUE in c[-1] for c in calls), "a finished one just opens"
calls.clear()
drafts.clear()
r.reopen(snap, NOW + 15)
assert [c[1] for c in calls if c[0] == "terminal"] == ["t2", "t6", "t7"], calls
calls.clear()
for i in range(20):
    r.reopen(snap, NOW + 100 + 40 * i)
assert sum(c[0] == "terminal" and c[1] == "t1" for c in calls) == restore.TRIES - 1, "a session that keeps dying is left alone"
bad = Path(tempfile.mkdtemp())
(bad / "b.jsonl").write_text('{"at_ms": 1}\n{"at_ms": 5}{"at_ms": 6}\n{"at_ms')
(bad / "a.jsonl").write_text('{"at_ms": 2}\n')
restore.LEDGER = bad
assert [e["at_ms"] for e in read()] == [1, 2], "bad lines are skipped, order is by time"
print("ok")
