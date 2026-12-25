"""python3 evals/test_thread.py: a session opens as a conversation: prompts and replies in order, without tool traffic or injected text."""
import json, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402


def rec(kind, content, n, **extra):
    return json.dumps({"type": kind, "timestamp": f"2026-12-25T00:00:{n:02}Z", "message": {"content": content}, **extra})


f = Path(tempfile.mkdtemp()) / "t.jsonl"
f.write_text("\n".join([
    rec("user", "First <system-reminder>hidden</system-reminder>ask", 1),
    rec("assistant", [{"type": "text", "text": "On it."}, {"type": "tool_use", "id": "x", "name": "Bash", "input": {}}], 2),
    rec("user", [{"type": "tool_result", "tool_use_id": "x", "content": "secret output"}], 3),
    rec("user", "<task-notification>done</task-notification>", 4),
    rec("user", "summary", 5, isCompactSummary=True),
    rec("user", "from the harness", 6, origin={"kind": "system"}),
    rec("assistant", [{"type": "text", "text": "Done."}], 7),
    rec("user", [{"type": "text", "text": "Thanks"}], 8)]))
agents = []
server.agent_sessions = lambda: {"term_a": {"transcript": str(f)}, "term_b": {"transcript": None}}
server.cmux2.snapshot = lambda: {"agents": agents}
server.checked_cmux = lambda *args: "1. Yes\n2. No\n"

got = server.thread("term_a")
assert [(m["who"], m["text"]) for m in got["messages"]] == [("you", "First ask"), ("agent", "On it."), ("agent", "Done."), ("you", "Thanks")], got
assert (got["blocked"], got["screen"]) == (False, "")
agents.append({"terminal_id": "term_a", "state": "blocked"})
assert (server.thread("term_a")["blocked"], server.thread("term_a")["screen"]) == (True, "1. Yes\n2. No"), "a menu shows its screen"
assert server.thread("term_b") == {"messages": [], "blocked": False, "screen": "1. Yes\n2. No"}, "no transcript: the screen stands in"
f.write_text("\n".join([rec("user", "<command-message>go</command-message><command-name>/go</command-name> <command-args>fast</command-args>", 1),
                         rec("assistant", [{"type": "text", "text": "```\n" + "x" * server.FULL_CHARS + "\n```\nafter"}], 2)]))


def closed(*args):
    raise RuntimeError("no such tab")


server.checked_cmux = closed
got = server.thread("term_a")
assert got["messages"][0]["text"] == "/go fast", got["messages"][0]
assert got["messages"][1]["text"].count("```") == 2, "a cut code block keeps its opening mark"
assert (got["blocked"], got["screen"], len(got["messages"])) == (True, "", 2), "no screen: the conversation still shows"
print("ok")
