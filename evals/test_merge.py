"""python3 evals/test_merge.py: a note joins the tab that owns its goal, can be undone, and finished tabs that ask nothing leave the list."""
import json, sys, tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

A, B, C = ("term_" + c * 32 for c in "abc")


def tab(i, title, **kw):
    return {"id": i, "title": title, "workspace": "ws_1", "ws_title": "Content", "agent": "claude", "status": "waiting", "transcript": f"/x/{title}.jsonl",
            "cwd": "/x", "action": None, "ask": "Which three?", "recap": "", "full": title, "turn_role": "assistant", "subagents": [], **kw}


tabs = [tab(A, "New note"), tab(B, "Pillars", action={"kind": "decision", "action": "Approve the pillars?"}), tab(C, "Gone", exited=True)]
calls, blocked = [], []
server.state = lambda: {"regions": [{"title": "Content", "sessions": tabs}]}
server.cmux2 = SimpleNamespace(CLI="cmux", snapshot=lambda: {"agents": blocked})
server.subprocess = SimpleNamespace(**{**vars(server.subprocess), "run": lambda a, **k: calls.append((a, k.get("input"))) or SimpleNamespace(returncode=0, stderr="", stdout="")})
server.CAPTURE_LOG = Path(tempfile.mkdtemp()) / "captures.jsonl"
server.CAPTURE_LOG.write_text(json.dumps({"id": "w1", "at": server.time.time(), "text": "From my phone: pillars?", "routed": "new", "surface": A, "workspace": "ws_0"}) + "\n")


def refused(*args):
    try:
        server.merge_capture(*args, "g", "f")
    except ValueError:
        return not calls
    return False


listed = server.goal_tabs(A)
assert listed == f"{B} | Content | Pillars | Approve the pillars?", listed
assert refused(A, A) and refused(A, C) and refused(A, "term_" + "d" * 32)
blocked.append({"terminal_id": B, "state": "blocked"})
assert refused(A, B), "a message would answer the menu"
blocked.clear()

row = server.merge_capture(A, B, "Pick the pillars", "The reel's four tests")
sent = calls.pop()
assert B in sent[0] and "From my phone: pillars?" in sent[1] and "The reel's four tests" in sent[1] and row["id"] in sent[1]
assert [r["id"] for r in server.recent_captures()] == [row["id"]], "the merge replaces the note's first row"

assert refused(B, A), "two tabs that pick each other must not both close"
tabs.append(tab("term_" + "e" * 32, "Later note"))
assert refused("term_" + "e" * 32, A), "A is closing"

opened = []
server.cmux = lambda *a: json.dumps({"windows": [{"workspaces": [{"id": "ws_9", "title": server.SCRATCH}]}]})
server.checked_cmux = lambda *a: opened.append(a) or f"OK {C}"
back = server.redirect_capture(row["id"], "new")
assert "Ignore the capture" in calls.pop()[1] and back["surface"] == C and back["workspace"] == "ws_9"
assert any("--resume 'New note'" in x or "--resume New note" in x for x in opened[0]), opened[0]

server.cached_action = lambda full: {"kind": "none" if full == "quiet" else "decision"}
done = tab(A, "quiet")
for t, unread, clears in ((done, "Claude finished", True), (done, "Claude reported an error", False), (done, None, False),
                          (tab(A, "asks"), "Claude finished", False), ({**done, "turn_role": "user"}, "Claude finished", False),
                          ({**done, "subagents": [{"status": "running"}]}, "Claude finished", False)):
    calls.clear()
    server.clear_finished(t, {A: unread} if unread else {})
    assert bool(calls) == clears, (t["title"], unread)
print("ok")
