"""python3 evals/test_tab_icons.py: Claude tabs get the right color icon; other tabs and hand-picked icons are left alone."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tab_icons import ICONS, changes  # noqa: E402


def tab(i, name=None, icon=None):
    return {"id": f"tab_{i}", "content_id": i, "name": name, "extra": {"icon": icon} if icon else {}}


snap = {"agents": [{"terminal_id": i, "extra": {"agent": "claude"}} for i in "abcdef"] + [{"terminal_id": "g", "extra": {"agent": "agy"}}],
        "tabs": [tab("a"), tab("b", "🔄 🧵 Job"), tab("c", "✅ Job"), tab("d", "MAIN: Big"), tab("e", "Mine", "🍕"), tab("f", "Same", ICONS["claude"]),
                 tab("g", "agy"), tab("h", "Claude quit", ICONS["claude"]), tab("i", "shell")]}
got = dict(changes(snap, {"b": "working", "d": "blocked", "a": None}))
assert got == {"tab_a": ICONS["claude"], "tab_b": ICONS["spinoff-working"], "tab_c": ICONS["done"], "tab_d": ICONS["claude-blocked"], "tab_h": None}, got
print("ok")
