#!/usr/bin/env python3
"""Checks for the auto-done pass on a temp work.json and a synthetic transcript: no live state, no model calls.

Usage: python3 evals/test_judge.py   (exit 0 when all pass)
"""
import json, os, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import server  # noqa: E402

failures = []


def check(name, got, want):
    if got != want:
        failures.append(f"{name}: got {got!r}, want {want!r}")


def transcript(dirpath):
    p = Path(dirpath) / "s.jsonl"
    recs = [{"type": "user", "timestamp": "2026-12-01T00:00:00Z", "origin": {"kind": "human"}, "message": {"role": "user", "content": "send it"}},
            {"type": "assistant", "timestamp": "2026-12-01T00:00:05Z", "message": {"role": "assistant", "content": [{"type": "text", "text": "Sent to Axel."}]}}]
    p.write_text("".join(json.dumps(r) + "\n" for r in recs))
    old = time.time() - 2 * server.JUDGE_IDLE
    os.utime(p, (old, old))
    return str(p)


def votes(states):
    """Fake model_call that returns the given states in turn."""
    it = iter(states)
    return lambda rules, payload, schema: ({"state": next(it), "note": "n", "next": "", "waits_on": "nobody"}, 0.001)


def main():
    d = tempfile.mkdtemp()
    tr = transcript(d)
    server.WORK = Path(d) / "work.json"
    item = {"id": "w1", "title": "T", "goal": "g", "people": [], "sources": [], "state": "active", "note": "", "next": "",
            "waits_on": "", "sessions": [tr], "created": 0, "updated": 0}
    server.save_work({"seeded": True, "items": {"w1": item}, "skip": [], "proposal": None})
    server.state = lambda: {"regions": []}
    server.live_tabs = lambda st: {}

    server.model_call = votes(["done", "done", "robert"])
    check("split vote keeps item", server.judge_pass(), {"w1": "robert"})
    check("split vote state", server.load_work()["items"]["w1"]["state"], "active")

    check("unchanged session not re-judged", server.judge_pass(), {})

    w = server.load_work(); w["items"]["w1"].pop("judged"); server.save_work(w)
    server.model_call = votes(["done", "done", "done"])
    check("unanimous vote", server.judge_pass(), {"w1": "done"})
    it = server.load_work()["items"]["w1"]
    check("done state", (it["state"], it["auto_done"]), ("done", True))

    server.work_edit({"op": "update", "id": "w1", "state": "active"})
    it = server.load_work()["items"]["w1"]
    check("reopen clears auto_done", (it["state"], "auto_done" in it), ("active", False))
    check("reopened item not re-judged", server.judge_pass(), {})

    server.live_tabs = lambda st: {tr: {"needs": True, "status": "waiting"}}
    w = server.load_work(); w["items"]["w1"].pop("judged"); server.save_work(w)
    check("item with a tab asking is skipped", server.judge_pass(), {})

    print("\n".join(failures) or "all judge checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
