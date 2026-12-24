"""python3 evals/test_tab_marks.py: the working mark goes on, comes off, and keeps MAIN / 🧵 / ✅ and new names intact, and old ↳ / ✓ marks are updated."""
import json, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tab_marks import Marks  # noqa: E402

titles = {"a": "↳ Job", "b": "MAIN: Big", "c": "✳ Claude Code", "d": "🔄 Left over"}


def cmux(*args):
    if args[0] == "rename-tab":
        titles[args[args.index("--surface") + 1]] = args[-1]
        return ""
    return json.dumps({"windows": [{"workspaces": [{"id": "w", "panes": [{"surfaces": [
        {"id": k, "title": v, "type": "terminal", "named": True} for k, v in titles.items()]}]}]}]})


log = Path(tempfile.mkdtemp()) / "events.jsonl"
log.touch()
m = Marks(cmux, log)


def report(tab, *states):
    with log.open("a") as f:
        f.write(json.dumps({"name": "program_status.changed", "surface_id": tab, "payload": {"records": [{"state": s} for s in states]}}, separators=(",", ":")) + "\n")


def look():
    m.read()
    m.apply()
    return titles


report("a", "working"), report("b", "working"), report("c", "working")
assert look() == {"a": "🔄 🧵 Job", "b": "🔄 MAIN: Big", "c": "✳ Claude Code", "d": "Left over"}, titles
titles["a"] = "✓ Job"  # renamed mid-turn
assert look()["a"] == "🔄 ✅ Job", titles
report("a", "done"), report("b", "blocked")
assert (look()["a"], titles["b"]) == ("✅ Job", "🚨 MAIN: Big"), titles
report("b", "idle")
assert look()["b"] == "MAIN: Big", titles
report("a", "working")
log.rename(log.with_name("events.jsonl.1"))  # rotated before the last line was read
log.touch()
report("b", "working")
assert (look()["a"], titles["b"]) == ("🔄 ✅ Job", "🔄 MAIN: Big"), titles
with log.open("a") as f:
    f.write('{"name":"program_status.changed","surf')  # half-written line
assert look()["a"] == "🔄 ✅ Job"
print("ok")
