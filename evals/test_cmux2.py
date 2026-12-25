"""python3 evals/test_cmux2.py: an agent that exits mid-task leaves no working state behind for the next one in its tab."""
import json, os, sys, tempfile
from pathlib import Path

os.environ["OVERWORLD_CMUX_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cmux2  # noqa: E402
from tab_marks import Marks  # noqa: E402

agents = []
cmux2.snapshot = lambda: {"agents": agents, "terminals": [], "tabs": []}
cmux2.claude_sessions = dict
marks = Marks(None, cmux2.DIR / "events.jsonl")
seen = cmux2.sync({})


def look(*states):
    global seen
    agents[:] = [{"terminal_id": "term_a", "state": s, "extra": {}} for s in states]
    seen = cmux2.sync(seen)
    return marks.read().get("term_a")


assert look("working") == "working"
assert look() is None, "the agent exited"
assert look("idle") is None, "a new agent waits in the same tab"
assert look("blocked") == "blocked"
print("ok")
