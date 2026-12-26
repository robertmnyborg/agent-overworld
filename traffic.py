"""What open Claude sessions are doing right now, for the packets on Branches (/api/traffic).

Each event is a line its transcript just gained, so nothing on the page moves without one:
  call    the session started a tool       result  the tool answered
  prompt  Robert wrote to it               reply   it finished its turn
  message another session's message arrived; `from` is the sender's tab
Reads happen only while a page asks. agy sessions have no events here.
"""
import json, re, threading, time
from datetime import datetime
from pathlib import Path

RECENT = 600  # seconds a message between sessions stays on the map, so the first read looks back this far
TAIL = 1_000_000  # bytes read at most per session and look
EVERY = 0.5  # seconds between looks, however many pages ask

PEER = re.compile(r'(?:Another Claude session sent a message:\s*)?<cross-session-message from="uds:[^"]*?(\d+)\.sock"')
AGENT = re.compile(r"(?:<task-notification>.{0,300}?)?\[cmux agent message\] from (Spin-off: )?([^\n]+)", re.S)

_lock = threading.Lock()
_offsets = {}  # transcript path -> bytes read so far
_cut = set()  # transcripts whose next record was entered part way through
_newest = {}  # transcript path -> newest time read in it
_events = []
_seq = int(time.time() * 1000)  # higher after every restart, so a page's old cursor stays valid
_looked = 0


def _text(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def sender(text, sessions, roles):
    """(is this another session's message, the sender's tab or None when that is not known)"""
    m = PEER.match(text)
    if m:
        return True, next((s["surfaceId"] for s in sessions if s["pid"] == int(m[1])), None)
    m = AGENT.match(text)
    if not m:
        return False, None
    name, tab_of = m[2].strip(), {s["sessionId"]: s["surfaceId"] for s in sessions}
    ids = [r["session"] for r in roles if r["job"] == name] if m[1] else [r["main"] for r in roles if r["main_title"] == name]
    return True, next((tab_of[i] for i in ids if i in tab_of), None)


def events_of(e, tab, sessions, roles):
    """The events in one transcript record."""
    queued = e.get("attachment") or {}
    if e.get("type") == "attachment" and queued.get("type") == "queued_command":  # arrived while the session was working
        e = {**e, "type": "user", "message": {"content": queued["prompt"]}, "origin": queued.get("origin"), "isMeta": queued.get("isMeta")}
    if e.get("type") not in ("user", "assistant") or not e.get("timestamp") or e.get("isSidechain"):
        return []
    at = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp()
    msg = e.get("message") or {}
    content = msg.get("content")
    kinds = [b.get("type") for b in content if isinstance(b, dict)] if isinstance(content, list) else []
    if e["type"] == "assistant":
        out = ["call"] * kinds.count("tool_use") + (["reply"] if "text" in kinds and msg.get("stop_reason") == "end_turn" else [])
        return [{"at": at, "tab": tab, "kind": k} for k in out]
    if "tool_result" in kinds:
        return [{"at": at, "tab": tab, "kind": "result"}] * kinds.count("tool_result")
    text = _text(content).lstrip()
    peer, source = sender(text, sessions, roles)
    if peer:
        return [{"at": at, "tab": tab, "kind": "message", "from": source}] if source and source != tab else []
    typed = (e.get("origin") or {}).get("kind") in (None, "human") and not e.get("isMeta") and not e.get("isCompactSummary")
    return [{"at": at, "tab": tab, "kind": "prompt"}] if text and typed and not text.startswith("<task-notification") else []


def new_records(path):
    """Records added since the last look. The first look takes the end of the file."""
    size, seen = path.stat().st_size, _offsets.get(path, 0)
    if size < seen:  # rewritten shorter
        seen = 0
        _cut.discard(path)
    start = max(seen, size - TAIL)
    if start != seen:
        _cut.add(path)
    with path.open("rb") as f:
        f.seek(start)
        raw = f.read(size - start)
    end = raw.rfind(b"\n") + 1  # a record still being written waits for the next look
    _offsets[path] = start + end
    lines = raw[:end].splitlines()
    if lines and path in _cut:  # the reading began inside this record
        _cut.discard(path)
        lines = lines[1:]
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError as e:
            print(f"{time.strftime('%H:%M:%S')} traffic: {path.name}: unreadable record: {e}"[:300], flush=True)
    return out


def look(sessions, roles, now):
    global _seq
    found = []
    for s in sessions:
        path = Path(s.get("transcriptPath") or "")
        if not path.is_file():
            continue
        if path not in _offsets and now - path.stat().st_mtime > RECENT:
            _offsets[path] = path.stat().st_size
            continue
        try:
            for e in new_records(path):
                at = _newest[path] = max(e.get("timestamp") or "", _newest.get(path, ""))
                if e.get("type") == "attachment":  # stamped when it was queued, written when the session took it in
                    e = {**e, "timestamp": at}
                found += events_of(e, s["surfaceId"], sessions, roles)
        except OSError as e:
            print(f"{time.strftime('%H:%M:%S')} traffic: {path.name}: {e!r}"[:300], flush=True)
    fits = lambda x: now - x["at"] < (RECENT if x["kind"] == "message" else 15)
    _events[:] = filter(fits, _events)
    for x in sorted(filter(fits, found), key=lambda x: x["at"]):
        _seq += 1
        _events.append({"seq": _seq, **x})


def since(seq, sessions, roles):
    """Events after `seq`. sessions and roles are read only when it is time to look again."""
    global _looked
    with _lock:
        now = time.time()
        if now - _looked >= EVERY:
            _looked = now
            look(sessions(), roles(), now)
        return {"seq": _seq, "events": [e for e in _events if e["seq"] > seq]}
