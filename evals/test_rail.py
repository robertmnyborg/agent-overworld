"""python3 evals/test_rail.py: the phone rail puts every session under its own workspace, linked to its own tab, with the desktop rail's states."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rail import STALE_MS, build  # noqa: E402

NOW = 10_000_000


def agent(term, state="idle", at=NOW):
    return {"terminal_id": term, "state": state, "updated_at_ms": str(at), "extra": {"agent": "claude"}}


def tab(n, pane, name, index=0):
    return {"id": f"tab_{n}", "content_id": f"term_{n}x", "pane_id": pane, "name": name, "index": index}


def ws(i, pos, group=None, name=None, **extra):
    return {"id": f"ws_{i}", "name": name or f"W{i}", "index": pos, "sidebar_position": pos, "group_id": group, "extra": extra}


spaces = [ws(3, 3), ws(1, 1, "grp_a", "Area"), ws(2, 2, "grp_a"), ws(0, 0, kind="home")]
snap = {
    "screens": [{"id": f"screen_{i}", "workspace_id": f"ws_{i}"} for i in range(4)],
    "panes": [{"id": f"pane_{i}", "screen_id": f"screen_{i}"} for i in range(4)],
    "tabs": [tab(5, "pane_2", "🧵 Kid", 1), tab(4, "pane_2", "🔄 MAIN: Job", 0), tab(6, "pane_2", "~", 2), tab(7, "pane_3", "✅ Kid", 0),
             tab(8, "pane_3", "shell", 1), tab(9, "pane_3", "🚨 Ask", 2), tab(1, "pane_3", "Old", 3), tab(2, "pane_0", "Home tab")],
    "agents": [agent("term_4x", "working"), agent("term_5x", "done", 5), agent("term_6x"), agent("term_7x"), agent("term_9x", "blocked", 9),
               agent("term_1x", "working", NOW - STALE_MS - 1), agent("term_2x", "blocked")],
    "notifications": [{"unread": True, "terminal_id": "term_7x"}, {"unread": False, "terminal_id": "term_6x"}],
}
got = build(snap, spaces, [{"id": "grp_a", "name": "Area", "collapsed": True}], NOW)
area, w3 = got["tree"]
assert (area["name"], area["collapsed"], [w["id"] for w in area["workspaces"]]) == ("Area", True, ["ws_2"]), area
rows = area["workspaces"][0]["sessions"] + w3["sessions"]
assert [(s["tab"], s["name"], s["role"], s["state"]) for s in rows] == [
    ("tab_4", "Job", "main", "working"), ("tab_5", "Kid", "spinoff", "turn"), ("tab_6", "W2", None, "idle"),
    ("tab_7", "Kid", "done", "turn"), ("tab_9", "Ask", None, "needs"), ("tab_1", "Old", None, "stale")], rows
assert [s["tab"] for s in got["waiting"]] == ["tab_9", "tab_5", "tab_7"], got["waiting"]  # input first, then oldest
own = {t["content_id"]: t["id"] for t in snap["tabs"]}
assert all(own[s["terminal"]] == s["tab"] for s in rows + got["waiting"])
print("ok")
