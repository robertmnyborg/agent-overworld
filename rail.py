"""The left rail as data, for the phone page (/api/rail): what waits on Robert, then folders > workspaces > sessions.

Same order, folders and state rules as the desktop rail (cmux-agent-kit/extensions/action-rail/src/main.ts); change both together.
"""
import json, re, subprocess, time

import cmux2

STALE_MS = 30 * 60_000
STATUS_MARK = re.compile("[\U0001F504\U0001F6A8\u2733]")  # 🔄 🚨 ✳: the state is shown by color
ROLE = re.compile("^(MAIN(?=:)|\U0001F9F5|\u2705)")
ROLES = {"MAIN": "main", "\U0001F9F5": "spinoff", "\u2705": "done"}
LOUD = ("needs", "turn")


def listing(*args):
    out = subprocess.run([cmux2.CLI, *args, "--json"], capture_output=True, text=True, timeout=15)
    if out.returncode:
        raise RuntimeError(f"cmux {' '.join(args)}: {out.stderr.strip()[:200]}")
    return json.loads(out.stdout)


def session_state(agent, unread, now_ms):
    if agent["state"] == "blocked":
        return "needs"
    if agent["state"] == "working":
        return "stale" if now_ms - int(agent["updated_at_ms"]) > STALE_MS else "working"
    return "turn" if unread else "idle"  # "done" means the session ended, which asks nothing


def build(snap, spaces, groups, now_ms, dock=None):
    """dock: the session shown beside the map (server.py), which still belongs to the workspace it came from."""
    if dock and not any(w["id"] == dock["home_ws"] for w in spaces):  # its only tab left, so cmux closed it; it comes back with the tab
        at = dock.get("home_pos")
        spaces = [*spaces, {"id": dock["home_ws"], "name": dock["home_ws_title"], "group_id": dock.get("home_folder"), "extra": {},
                            "index": 1e6, "sidebar_position": None if at is None else at - 0.5}]
    agent_at = {a["terminal_id"]: a for a in snap["agents"] if a.get("terminal_id")}
    unread = {n["terminal_id"] for n in snap["notifications"] if n["unread"] and n.get("terminal_id")}
    ws_of_screen = {s["id"]: s["workspace_id"] for s in snap["screens"]}
    ws_of_pane = {p["id"]: ws_of_screen[p["screen_id"]] for p in snap["panes"]}
    spaces = sorted((w for w in spaces if w["extra"].get("kind") != "home"),
                    key=lambda w: w["index"] if w["sidebar_position"] is None else w["sidebar_position"])
    sessions = {w["id"]: [] for w in spaces}
    names = {w["id"]: w["name"] for w in spaces}
    # the docked tab goes in last, once the tabs before it are there
    for t in sorted(snap["tabs"], key=lambda t: (bool(dock) and t["content_id"] == dock["surface"], t["index"])):
        ws, agent = ws_of_pane[t["pane_id"]], agent_at.get(t["content_id"])
        beside = dock and t["content_id"] == dock["surface"]
        if beside:
            ws = dock["home_ws"]
        if ws not in sessions or not agent:
            continue
        raw = STATUS_MARK.sub("", t["name"] if t["name"] and t["name"] != "~" else names[ws]).strip()
        role = ROLE.match(raw)
        sessions[ws].insert(dock["home_index"] if beside else len(sessions[ws]), {"tab": t["id"], "terminal": t["content_id"], "ws_name": names[ws],
                             "agent": (agent.get("extra") or {}).get("agent"),
                             "name": re.sub("^(MAIN:|\U0001F9F5|\u2705)\\s*", "", raw),
                             "role": ROLES[role.group()] if role else None,
                             "state": session_state(agent, t["content_id"] in unread, now_ms), "at": int(agent["updated_at_ms"])})
    waiting = sorted((s for rows in sessions.values() for s in rows if s["state"] in LOUD), key=lambda s: (s["state"] != "needs", s["at"]))
    folder_of = {g["id"]: {"id": g["id"], "name": g["name"], "collapsed": bool(g.get("collapsed")), "workspaces": []} for g in groups}
    tree, placed = [], set()
    for w in spaces:
        row = {"id": w["id"], "name": w["name"], "sessions": sessions[w["id"]]}
        folder = folder_of.get(w["group_id"])
        if not folder:
            tree.append(row)
            continue
        if folder["id"] not in placed:
            placed.add(folder["id"])
            tree.append(folder)
        if w["name"] != folder["name"] or row["sessions"]:  # the import gave each folder an empty workspace of its own name
            folder["workspaces"].append(row)
    return {"waiting": waiting, "tree": tree}


def read(dock=None):
    return build(cmux2.snapshot(), listing("workspace", "list"), listing("workspace", "group", "list"), time.time() * 1000, dock)
