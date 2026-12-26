#!/usr/bin/env python3
"""PROTOTYPE. Serves proto/branches-motion.html on :7719 with real data: passes everything else to the live Overworld on :7717
and adds /api/traffic, the events the page animates. Run: python3 proto/motion_server.py

One event per line written to an open session's transcript:
  call   the session started a tool            result  the tool answered
  prompt Robert sent the session something     reply   the session finished its turn
  message another session's message arrived (from = the sender's tab, when it is still open)
"""
import json, re, threading, time, urllib.error, urllib.request
from collections import deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE, LIVE, PORT = Path(__file__).resolve().parent, "http://127.0.0.1:7717", 7719
BACKFILL = 4_000_000  # bytes read from the end of a transcript the first time, to find recent messages
events, offsets, lock = deque(maxlen=2000), {}, threading.Lock()
seq = 0


def live(path, body=None):
    req = urllib.request.Request(LIVE + path, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.headers.get("Content-Type"), r.read()


def bare(title):
    return re.sub(r"^(MAIN:|🧵|✅|🔄|🚨|\s)+", "", title or "").strip()


def text_of(content):
    return content if isinstance(content, str) else "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def sender(text, tabs, by_session):
    """(tab id or None, name) for a message from another session, or None when the text is not one."""
    m = re.match(r'Another Claude session sent a message:\s*<cross-session-message from="uds:[^"]*?(\d+)\.sock"(?: from-name="([^"]*)")?', text)
    if m:
        f = Path.home() / ".claude" / "sessions" / f"{m[1]}.json"
        tab = by_session.get(json.loads(f.read_text())["sessionId"]) if f.is_file() else None
        return tab or tabs.get(bare(m[2])), m[2] or "a closed session"
    m = re.search(r"\[cmux agent message\] from (?:Spin-off: )?(.+)", text[:600])
    return (tabs.get(bare(m[1])), m[1].strip()) if m else None


def read(tab, path, tabs, by_session):
    size, first = path.stat().st_size, tab not in offsets
    start = max(0, size - BACKFILL) if first else offsets[tab]
    if size <= start:
        offsets[tab] = size
        return []
    with path.open("rb") as f:
        f.seek(start)
        raw = f.read()
    end = raw.rfind(b"\n") + 1  # a line still being written waits for the next pass
    offsets[tab] = start + end
    out = []
    for line in raw[:end].splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            if first:
                continue  # the first line of a tail is cut mid-record
            raise
        if e.get("type") not in ("user", "assistant") or not e.get("timestamp") or e.get("isSidechain"):
            continue
        at = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp()
        msg = e.get("message") or {}
        content = msg.get("content")
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        add = lambda kind, **k: out.append({"at": at, "tab": tab, "kind": kind, **k})
        if e["type"] == "assistant":
            for b in blocks:
                if b.get("type") == "tool_use":
                    add("call", label=b["name"])
                elif b.get("type") == "text" and msg.get("stop_reason") == "end_turn":
                    add("reply")
            continue
        if any(b.get("type") == "tool_result" for b in blocks):
            for b in blocks:
                if b.get("type") == "tool_result":
                    add("result")
            continue
        text = text_of(content).lstrip()
        who = sender(text, tabs, by_session)
        if who:
            add("message", **{"from": who[0], "name": who[1]})
        elif text and not e.get("isMeta") and not e.get("isCompactSummary") and not text.startswith("<task-notification") and (e.get("origin") or {}).get("kind") in (None, "human"):
            add("prompt")
    return [x for x in out if x["kind"] == "message"] if first else out  # history is only needed for messages


def watch():
    global seq
    sessions, checked = [], 0
    while True:
        try:
            if time.time() - checked > 5:
                st = json.loads(live("/api/state")[2])
                sessions = [s for r in st["regions"] for s in r["sessions"] if s.get("transcript", "") and s.get("agent") == "claude"]
                checked = time.time()
            tabs = {bare(s["title"]): s["id"] for s in sessions}
            by_session = {Path(s["transcript"]).stem: s["id"] for s in sessions}
            new = [x for s in sessions if Path(s["transcript"]).is_file() for x in read(s["id"], Path(s["transcript"]), tabs, by_session)]
            with lock:
                for x in sorted(new, key=lambda x: x["at"]):
                    seq += 1
                    events.append({"seq": seq, **x})
        except (OSError, ValueError, KeyError) as e:
            print(f"{time.strftime('%H:%M:%S')} watch failed: {e!r}", flush=True)
        time.sleep(0.5)


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, ctype, data):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def forward(self, body=None):
        try:
            self.reply(*live(self.path, body))
        except urllib.error.HTTPError as e:
            self.reply(e.code, "application/json", e.read())

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/proto/branches-motion.html"):
            self.reply(200, "text/html; charset=utf-8", (HERE / "branches-motion.html").read_bytes())
        elif path == "/api/traffic":
            since = int(self.path.split("since=")[1]) if "since=" in self.path else -1
            with lock:
                self.reply(200, "application/json", json.dumps({"seq": seq, "events": [e for e in events if e["seq"] > since]}).encode())
        else:
            self.forward()

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path == "/api/log":  # keep trial opens out of the live page's usage log
            return self.reply(200, "application/json", b"{}")
        self.forward(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=watch, daemon=True).start()
    print(f"prototype on http://127.0.0.1:{PORT}/proto/branches-motion.html", flush=True)
    server.serve_forever()
