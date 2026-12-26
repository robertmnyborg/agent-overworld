"""python3 evals/test_traffic.py: the packets on Branches are real transcript events, each once, with the right sender."""
import json, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import traffic  # noqa: E402

traffic.EVERY = 0
tmp = Path(tempfile.mkdtemp())
stamp = lambda ago=0: datetime.fromtimestamp(time.time() - ago, timezone.utc).isoformat().replace("+00:00", "Z")
rec = lambda kind, content, ago=0, **x: json.dumps({"type": kind, "timestamp": stamp(ago), "message": {"content": content, **x.pop("msg", {})}, **x}) + "\n"
a, b = tmp / "a.jsonl", tmp / "b.jsonl"
sessions = [{"sessionId": "a", "surfaceId": "term_a", "pid": 11, "transcriptPath": str(a)}, {"sessionId": "b", "surfaceId": "term_b", "pid": 22, "transcriptPath": str(b)},
            {"sessionId": "c", "surfaceId": "term_c", "pid": 33, "transcriptPath": None}]
roles = [{"session": "closed", "job": "Side job", "main": "a", "main_title": "Lead"}, {"session": "b", "job": "Side job", "main": "a", "main_title": "Lead"}]
cursor = -1


def look():
    global cursor
    got = traffic.since(cursor, lambda: sessions, lambda: roles)
    cursor = got["seq"]
    return [(e["tab"], e["kind"], e.get("from")) for e in got["events"]]


def add(path, *lines):
    with path.open("a") as f:
        f.write("".join(lines))


peer = 'Another Claude session sent a message:\n<cross-session-message from="uds:/tmp/cc-socks/22.sock" from-name="B">\nhi'
b.write_text("")
add(a, rec("user", peer, 300), rec("user", "old prompt", 300), rec("user", peer, 1200))
assert look() == [("term_a", "message", "term_b")], "the first look finds only recent messages"
assert look() == [], "nothing twice"
add(a, rec("assistant", [{"type": "text", "text": "x"}, {"type": "tool_use"}, {"type": "tool_use"}], msg={"stop_reason": "tool_use"}))
assert look() == [("term_a", "call", None)] * 2, "one per tool, and text before a tool is not the end of the turn"
add(a, rec("user", [{"type": "tool_result", "content": "Another Claude session sent a message:"}]), rec("assistant", [{"type": "text", "text": "done"}], msg={"stop_reason": "end_turn"}))
assert look() == [("term_a", "result", None), ("term_a", "reply", None)]
add(a, rec("user", "typed"), rec("user", "meta", isMeta=True), rec("user", "sub", isSidechain=True), rec("user", "<task-notification>x"), rec("user", "tool", origin={"kind": "system"}))
assert look() == [("term_a", "prompt", None)], "only what Robert typed is a prompt"
hook = "<task-notification>\nStop hook feedback\n[cmux agent message] from {}\nMessage id: 1"
add(a, rec("user", hook.format("Spin-off: Side job")), rec("user", hook.format("Nobody known")))
add(b, rec("user", hook.format("Lead")))
assert sorted(look()) == [("term_a", "message", "term_b"), ("term_b", "message", "term_a")], "an open tab wins over a closed one; an unknown sender is not guessed"
line = rec("user", "half written")
add(a, line[:30])
assert look() == []
add(a, line[30:])
assert look() == [("term_a", "prompt", None)], "a record cut in half is read once it is whole"
traffic.TAIL = 400
add(a, rec("user", "x" * 1000), rec("user", "after a long gap"))
assert look() == [("term_a", "prompt", None)], "a long gap starts at a whole record"
with a.open("a") as f:  # a record bigger than one read, seen half written
    f.write(rec("user", "y" * 1000)[:-300])
assert look() == []
add(a, "z" * 200 + "\"}}\n", rec("user", "next"))
assert look() == [("term_a", "prompt", None)], "the rest of a cut record is skipped, the one after it is read"
add(a, "not json\n", rec("user", "after a bad line"))
assert look() == [("term_a", "prompt", None)], "one unreadable record does not lose the others"
a.write_text(rec("user", "rewritten"))
assert look() == [("term_a", "prompt", None)], "a transcript rewritten shorter is read from its start"
add(a, rec("user", "why does it say [cmux agent message] from Lead?"))
assert look() == [("term_a", "prompt", None)], "quoting a message is not one"
traffic.TAIL = 1_000_000
queued = lambda prompt, kind, ago=0, **x: json.dumps({"type": "attachment", "timestamp": stamp(ago), "attachment": {"type": "queued_command", "prompt": prompt, "origin": {"kind": kind}, **x}}) + "\n"
add(a, queued(peer.split("\n", 1)[1], "peer", isMeta=True))
assert look() == [("term_a", "message", "term_b")], "a message that arrives mid-turn"
add(a, queued(hook.format("Spin-off: Side job"), "task-notification"), queued("<task-notification>x", "task-notification"))
assert look() == [("term_a", "message", "term_b")], "a cmux message mid-turn, and a plain notification is nothing"
add(a, queued("typed", "human"), queued([{"type": "text", "text": "typed with a picture"}], "human"), json.dumps({"type": "attachment", "timestamp": stamp(), "attachment": {"type": "file"}}) + "\n")
assert look() == [("term_a", "prompt", None)] * 2, "typed mid-turn"
add(a, rec("user", [{"type": "tool_result", "content": "a slow step ended"}]), queued(peer.split("\n", 1)[1], "peer", 60, isMeta=True))
assert look() == [("term_a", "result", None), ("term_a", "message", "term_b")]
assert time.time() - traffic._events[-1]["at"] < 5, "a message that waited for a slow step counts from when it was taken in"
print("ok")
