"""Put "🔄 " in front of a tab's title while its agent is working, and take it off when the turn ends or it needs Robert.

Reads the status each agent reports to cmux (program_status.changed in ~/.cmuxterm/events.jsonl), not the hook events: a
SubagentStop hook after the last reply would leave a finished tab marked. A static mark, not an animation: one rename takes
about a second and every rename is a line in the event log that the map reads its statuses from.
"""
import json, re, time
from pathlib import Path

MARK = "🔄 "
OLD = {"↳ ": "🌱 ", "✓ ": "✅ "}  # marks before 2026-12-21; saved titles of closed tabs still carry them
LOG = Path.home() / ".cmuxterm" / "events.jsonl"
EVERY = 2  # seconds between looks at the event log
RECHECK = 15  # seconds between full checks, for tabs renamed mid-turn and marks left by a restart
OWN_SPINNER = re.compile(r"[✳⠀-⣿]")  # an unnamed tab shows Claude's own title, which already animates


class Marks:
    def __init__(self, cmux, log=LOG):
        self.cmux, self.log = cmux, log  # cmux(*args) -> raw stdout, marks included
        self.inode, self.offset, self.working = None, 0, set()

    def _scan(self, path, start):
        with open(path, "rb") as f:
            f.seek(start)
            while (raw := f.readline()).endswith(b"\n"):  # a half-written last line waits for the next look
                start = f.tell()
                if b'"program_status.changed"' in raw:
                    e = json.loads(raw)
                    busy = any(r["state"] == "working" for r in e["payload"].get("records") or [])
                    (self.working.add if busy else self.working.discard)(e["surface_id"])
        return start

    def read(self):
        inode = self.log.stat().st_ino
        if inode != self.inode:  # first look, or the log rotated: finish the old file first
            old = self.log.with_name(self.log.name + ".1")
            if old.exists():
                self._scan(old, self.offset if old.stat().st_ino == self.inode else 0)
            self.inode, self.offset = inode, 0
        self.offset = self._scan(self.log, self.offset)
        return set(self.working)

    def tabs(self):
        raw = self.cmux("--json", "--id-format", "both", "tree", "--all")
        if not raw.strip():
            return {}  # cmux is not running
        return {s["id"]: (ws["id"], s["title"]) for w in json.loads(raw)["windows"] for ws in w["workspaces"]
                for p in ws["panes"] for s in p["surfaces"] if s["type"] == "terminal"}

    def wanted(self, tab, title):
        bare = title.replace(MARK, "")
        bare = OLD.get(bare[:2], bare[:2]) + bare[2:]
        return title if OWN_SPINNER.match(bare) else MARK + bare if tab in self.working else bare

    def apply(self):
        stale = [tab for tab, (_, title) in self.tabs().items() if self.wanted(tab, title) != title]
        for tab in stale:
            ws, title = self.tabs().get(tab, (None, ""))  # read again: each rename takes a second, and a tab can be renamed meanwhile
            if ws and self.wanted(tab, title) != title:
                self.cmux("rename-tab", "--workspace", ws, "--surface", tab, "--", self.wanted(tab, title))

    def run(self):
        shown, checked = None, 0
        while True:
            try:
                now = self.read()
                if now != shown or time.time() - checked > RECHECK:
                    self.apply()
                    shown, checked = now, time.time()
            except Exception as e:  # the thread must outlive one bad pass; the next one retries
                print(f"{time.strftime('%H:%M:%S')} tab marks failed: {e!r}"[:400], flush=True)
            time.sleep(EVERY)
