"""Give each Claude tab a color icon: the orange Claude mark, or its 🧵 / ✅, with a small 🔄 / 🚨 while it works or waits.

cmux 2.0 paints tab names and its own Claude mark in one color, so emojis in a name turn gray; a tab's own icon keeps its colors.
The emojis stay in the names too: the iPhone app shows names, not tab icons. An icon Robert picked himself is never replaced.
The pictures in tab_icons/ come from `swift tab_icons/make.swift tab_icons`.
"""
import base64, hashlib, json, os, socket, subprocess, tempfile
from pathlib import Path

import cmux2

FILES = {f.stem: f for f in (Path(__file__).resolve().parent / "tab_icons").glob("*.png")}
ICONS = {name: f"image:sha256-{hashlib.sha256(f.read_bytes()).hexdigest()}" for name, f in FILES.items()}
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


def wanted(name, state):
    role = "spinoff" if "🧵" in name[:5] else "done" if "✅" in name[:5] else "claude"
    return ICONS[f"{role}-{state}" if state else role]


def changes(snap, status):
    """(tab id, icon or None to remove ours) for each tab that shows the wrong icon."""
    claude = {a["terminal_id"] for a in snap["agents"] if (a.get("extra") or {}).get("agent") == "claude"}
    ours = set(ICONS.values())
    for t in snap["tabs"]:
        now = (t.get("extra") or {}).get("icon")
        if now and now not in ours:
            continue
        want = wanted(t["name"] or "", status.get(t["content_id"])) if t["content_id"] in claude else None
        if want != now:
            yield t["id"], want


def paint(status):
    for tab, icon in changes(cmux2.snapshot(), status):
        r = subprocess.run([cmux2.CLI, "tab", tab, "update", *(["--icon", icon] if icon else ["--clear-icon"])], capture_output=True, text=True, timeout=15)
        if r.returncode:
            raise RuntimeError(f"icon of {tab}: {(r.stderr or r.stdout).strip()[:200]}")
