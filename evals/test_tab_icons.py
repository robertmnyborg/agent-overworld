"""python3 evals/test_tab_icons.py: tabs get their model's icon, marks move from names into icons and read back, other tabs are left alone."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tab_icons import changes  # noqa: E402
from tab_roles import EARLIER, ICONS, kind, marked, split, with_role  # noqa: E402

old = next(f"image:sha256-{h}" for h, name in EARLIER.items() if name == "claude-spinoff")


def tab(i, name=None, icon=None):
    return {"id": f"tab_{i}", "content_id": i, "name": name, "extra": {"icon": icon} if icon else {}}


def icon(i, name):
    return ["tab", f"tab_{i}", "update", "--icon", ICONS[name]]


snap = {"agents": [{"terminal_id": i, "extra": {"agent": "claude"}} for i in "abcdefj"] + [{"terminal_id": i, "extra": {"agent": "agy"}} for i in "gl"],
        "tabs": [tab("a"), tab("b", "🧵 Job"), tab("c", "✅ Job", ICONS["claude-spinoff"]), tab("d", "MAIN: Big"), tab("e", "🧵 Mine", "🍕"), tab("f", "Same", ICONS["claude"]),
                 tab("g", "agy"), tab("h", "Claude quit", ICONS["claude"]), tab("i", "shell"), tab("j", "Job", old), tab("k", "Quit job", ICONS["claude-done"]), tab("l", "x", ICONS["claude"])]}
got = list(changes(snap, {"b": "working", "d": "blocked", "h": "working", "k": "working", "a": None}))
assert got == [icon("a", "claude"), icon("b", "claude-spinoff+working"), ["tab", "tab_b", "rename", "--name", "Job"], icon("c", "claude-done"), ["tab", "tab_c", "rename", "--name", "Job"],
               icon("d", "claude+blocked"), icon("g", "agy"), ["tab", "tab_h", "update", "--clear-icon"], icon("j", "claude-spinoff"), icon("l", "agy")], got
assert len(set(ICONS.values())) == 18 and kind(ICONS["claude-spinoff+blocked"]) == ("claude", "spinoff") and kind(ICONS["agy-done"]) == ("agy", "done") and kind("🍕") == kind(None) == (None, None)
assert with_role(None, "spinoff") == ICONS["claude-spinoff"] and with_role(ICONS["agy"], "done") == ICONS["agy-done"]
assert marked("Job", ICONS["claude-spinoff"]) == "🧵 Job" and marked("🧵 Job", old) == "🧵 Job"
assert marked("Job", ICONS["claude"]) == "Job" and marked("Job", None) == "Job" and marked(None, old) is None
assert split("✅ Job") == ("done", "Job") and split("MAIN: Big") == (None, "MAIN: Big")
print("ok")
