"""python3 evals/test_goal.py: the goal note never says done without proof, and Close only closes what it was asked to, in the state the page showed."""
import json, os, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

tmp = Path(tempfile.mkdtemp())
vote = lambda **k: {"goal": "Ship it", "missing": [], "state": "done", "proof": "It is **live** now.", "left": "", "unchecked": "", **k}
said = {"newest_turns": [{"robert": "ship it", "agent": "Merged. It is live now."}]}
settled = lambda *votes: server.settle_goal([vote(**v) for v in votes], said)["state"]
assert settled({}, {}, {}) == "done"
assert settled({}, {}, {"proof": "All tests pass."}) == "unsure", "a quote no reply contains"
assert settled({}, {}, {"proof": ""}) == "unsure"
assert settled({}, {}, {"missing": ["the docs"]}) == "unsure", "done with something missing"
assert settled({}, {}, {"state": "open", "left": "x"}) == "unsure", "one vote against"
assert settled({}, {"state": "open", "left": "x"}, {"state": "open", "left": "x"}) == "open"

# asks and replies out of a transcript: harness text and bare commands are not asks
at = "2026-12-26T10:00:00Z"
rec = lambda kind, text, **k: {"type": kind, "timestamp": at, "message": {"content": [{"type": "text", "text": text}]}, **k}
log = tmp / "s1.jsonl"
log.write_text("\n".join(json.dumps(r) for r in [
    rec("user", "Build it Routing rules: read /x.md and follow it."), rec("assistant", "On it."), rec("assistant", "Built."),
    rec("user", "<task-notification>done</task-notification>"), rec("user", "injected", isMeta=True), rec("user", "/reload-plugins")]))
assert server.goal_turns(log) == [["Build it", "Built."]], server.goal_turns(log)

# the note as served
server.GOALS, server.SPINOFFS = tmp / "goals.json", tmp
sess = {"agent": "claude", "transcript": str(log), "turn_at": at, "turn_role": "assistant", "full": "Built.", "pid": os.getpid()}
server.agent_sessions = lambda: {"term_a": sess}
server.alive = lambda pid: True
judged = []
server.judge_goal = lambda tr: judged.append(tr) or {"goal": "Build it", "state": "done", "proof": "Built.", "left": "", "unchecked": ""}
assert server.goal_note("term_a") == {"goal": "", "pending": True, "behind": False}
time.sleep(0.3)
assert server.goal_note("term_a")["state"] == "done" and len(judged) == 1
server.cached_action = lambda full: {"kind": "decision", "action": "Pick a color"}
assert (server.goal_note("term_a")["state"], server.goal_note("term_a")["left"]) == ("open", "Pick a color"), "it still needs him"
sess.update(turn_role="user", turn_at="later")
assert server.goal_note("term_a") == {"goal": "Build it", "behind": True}, "an old verdict does not outlive a new ask"
sess.update(turn_role=None, turn_at=None, full="")
assert server.goal_note("term_a")["behind"] is False, "compacted while idle: nothing is unanswered"
time.sleep(0.3)
sess.update(turn_role="user", turn_at="later", full="Built.")
server.GOALS.unlink()
assert server.goal_note("term_a")["pending"], "a first turn still running gets its goal from the ask"
time.sleep(0.3)
assert server.goal_note("term_a") == {"goal": "Build it", "behind": True}

# a running session changes with every step, yet only one check of it runs at a time
server.GOALS.unlink()
server.judge_goal = lambda tr: judged.append(tr) or time.sleep(0.5) or {"goal": "Build it", "state": "unsure"}
judged.clear()
for n in range(5):
    sess.update(turn_role="tool_use", turn_at=f"step {n}")
    server.goal_note("term_a")
    time.sleep(0.05)
assert len(judged) == 1, judged

# closing
A, B, OW = ("term_" + c * 32 for c in "abc")
tab = lambda i, **k: {"id": i, "title": i[:6], "status": "idle", "needs": False, "subagents": [], "turn_role": "assistant", **k}
tabs, closed = {}, []
server.state = lambda: {"regions": [{"sessions": list(tabs.values())}]}
server._where = lambda s: None if s in closed else ({"id": "ws_1", "title": "Overworld" if s in (OW, B) else "Work"}, None, 0)
server.checked_cmux = lambda *a: closed.append(a[a.index("--surface") + 1])
server.DOCK = tmp / "dock.json"


def refused(surface, seen="quiet"):
    try:
        server.close_session(surface, seen)
    except ValueError as e:
        return str(e)
    raise AssertionError("it closed")


for bad in ("", None, "--all", "term_a"):
    assert refused(bad) == "not a session id"
assert refused(A) == "that tab is already closed"
tabs.update({A: tab(A, status="working"), B: tab(B), OW: tab(OW)})
assert refused(A) == refused(A, "question") == "it started working again"
tabs[A] = tab(A, turn_role="user")
assert refused(A) == "it started working again", "the status has not caught up with the new turn yet"
agents = [{"terminal_id": A, "state": "blocked"}]
server.cmux2.snapshot = lambda: {"agents": agents}
tabs[A] = tab(A)
assert refused(A) == "it is waiting on an answer from you", "stopped on a permission"
agents.clear()
tabs[A] = tab(A, needs=True, status="waiting")
assert refused(A) == refused(A, "working") == "it is waiting on an answer from you"
assert refused(OW) == "that tab is part of the Overworld itself"
assert closed == [], closed
assert server.close_session(A, "question") == {"closed": A} and closed == [A]
server.DOCK.write_text(json.dumps({"surface": B}))
server.close_session(B, "quiet")
assert closed == [A, B] and not server.DOCK.exists(), "closing the docked tab clears the dock"
print("ok")
