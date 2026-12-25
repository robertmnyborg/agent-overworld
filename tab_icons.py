"""Give each Claude or Antigravity tab the color icon that says how it is doing, left of its name (tab_roles.py).

An icon Robert picked himself is never replaced.
The pictures come from `swift tab_icons/make.swift tab_icons`.
"""
import base64, json, os, socket, subprocess, tempfile
from pathlib import Path

import cmux2
from tab_roles import FILES, ICONS, NAME, icon_of, kind, split

SOCKET = os.environ.get("CMUX_TUI_SOCKET") or str(Path(tempfile.gettempdir()) / f"cmux-tui-{os.getuid()}" / "cmux-app-nightly.sock")


def upload():
    """Store the pictures in cmux. Storing one again is harmless: it is kept by its content."""
    for name, f in FILES.items():
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(10)
            s.connect(SOCKET)
            s.sendall(json.dumps({"id": 1, "cmd": "put-blob", "media_type": "image/png", "data": base64.b64encode(f.read_bytes()).decode()}).encode() + b"\n")
            reply = next(r for r in map(json.loads, s.makefile()) if r.get("id") == 1)
        if not reply.get("ok") or reply["data"]["icon"] != ICONS[name]:
            raise RuntimeError(f"cmux did not store {name}: {str(reply)[:200]}")


def changes(snap, status):
    """The cmux arguments that put each tab's icon and name right. Takes a raw snapshot."""
    runs = {a["terminal_id"]: (a.get("extra") or {}).get("agent") for a in snap["agents"]}
    for t in snap["tabs"]:
        now = icon_of(t)
        if now and now not in NAME:
            continue
        in_name, bare = split(t["name"] or "")
        was, role = kind(now)
        role = in_name or role
        model, state = runs.get(t["content_id"]), status.get(t["content_id"])
        if model not in ("claude", "agy"):
            if not role:
                if now:
                    yield ["tab", t["id"], "update", "--clear-icon"]
                continue
            model, state = was or "claude", None
        want = ICONS[model + (f"-{role}" if role else "") + (f"+{state}" if state else "")]
        if want != now:
            yield ["tab", t["id"], "update", "--icon", want]
        if in_name and bare:  # after the icon, so the mark is never lost in between
            yield ["tab", t["id"], "rename", "--name", bare]


def paint(status):
    for args in changes(cmux2.snapshot(raw=True), status):
        r = subprocess.run([cmux2.CLI, *args], capture_output=True, text=True, timeout=15)
        if r.returncode:
            raise RuntimeError(f"cmux {' '.join(args)}: {(r.stderr or r.stdout).strip()[:200]}")
