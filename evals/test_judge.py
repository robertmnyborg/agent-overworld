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


def transcript(dirpath, reply="Sent the folder link to Axel."):
    p = Path(dirpath) / "s.jsonl"
    recs = [{"type": "user", "timestamp": "2026-12-01T00:00:00Z", "origin": {"kind": "human"}, "message": {"role": "user", "content": "send Axel the link"}},
            {"type": "assistant", "timestamp": "2026-12-01T00:00:05Z", "message": {"role": "assistant", "content": [{"type": "text", "text": reply}]}}]
    p.write_text("".join(json.dumps(r) + "\n" for r in recs))
    old = time.time() - 2 * server.JUDGE_IDLE
    os.utime(p, (old, old))
    return str(p)


def votes(states, proof="Sent the folder link to Axel."):
    """Fake model_call: one vote per call, in turn."""
    it = iter(states)
    def call(rules, payload, schema, model="haiku", timeout=None):
        st = next(it)
        return {"goal": "Send Axel the link", "missing": [] if st == "done" else ["link"], "state": st,
                "proof": proof if st == "done" else "", "left": "" if st == "done" else "Send the link, waits on you", "unchecked": ""}, 0.0
    return call


def reset_judged():
    w = server.load_work()
    w["items"]["w1"].pop("judged", None)
    server.save_work(w)
    server.GOALS.unlink(missing_ok=True)


def main():
    d = tempfile.mkdtemp()
    tr = transcript(d)
    server.WORK = Path(d) / "work.json"
    server.GOALS = Path(d) / "goals.json"
    server.ACTIONS = Path(d) / "actions.json"
    server._actions["cache"] = None
    item = {"id": "w1", "title": "T", "goal": "g", "people": [], "sources": [], "state": "active", "note": "", "next": "",
            "waits_on": "", "sessions": [tr], "created": 0, "updated": 0}
    server.save_work({"seeded": True, "items": {"w1": item}, "skip": [], "proposal": None})
    server.state = lambda: {"regions": []}
    server.live_tabs = lambda st: {}
    classified = []
    def fake_action(full, prompt):  # a closed tab's reply gets classified on the spot
        classified.append(full)
        return {"kind": "none", "action": "Nothing needed.", "options": []}
    server.work_out_action = fake_action

    server.model_call = votes(["done", "done", "open"])
    check("split vote keeps item", server.judge_pass(), {"w1": "unsure"})
    check("split vote state", server.load_work()["items"]["w1"]["state"], "active")
    check("unchanged session not re-judged", server.judge_pass(), {})

    reset_judged()
    server.model_call = votes(["done", "done", "done"], proof="All done here.")
    check("proof not in reply is not done", server.judge_pass(), {"w1": "unsure"})

    reset_judged()
    server.model_call = votes(["done", "done", "done"])
    check("unanimous vote with real proof", server.judge_pass(), {"w1": "done"})
    it = server.load_work()["items"]["w1"]
    check("done fields", (it["state"], it["auto_done"], it["note"]), ("done", True, "Sent the folder link to Axel."))

    server.work_edit({"op": "update", "id": "w1", "state": "active"})
    it = server.load_work()["items"]["w1"]
    check("reopen clears auto_done", (it["state"], "auto_done" in it), ("active", False))
    check("reopened item not re-judged", server.judge_pass(), {})

    reset_judged()
    full = server.last_reply(tr)[3]
    server._action_cache()[server.action_key(full)] = {"kind": "decision", "action": "Pick one", "options": []}
    server.model_call = votes(["done", "done", "done"])
    check("reply that still asks Robert keeps item", server.judge_pass(), {"w1": "asks"})
    check("asking item stays active", server.load_work()["items"]["w1"]["state"], "active")
    server._action_cache().clear()

    reset_judged()
    server.live_tabs = lambda st: {tr: {"needs": True, "status": "waiting"}}
    check("item with a tab asking is skipped", server.judge_pass(), {})

    check("unclassified reply was classified, not assumed", len(classified) > 0, True)

    server.live_tabs = lambda st: {}
    reset_judged()
    server.state = lambda: {"regions": [], "error": "cmux is not running"}
    server.model_call = votes(["done", "done", "done"])
    check("cmux down: no pass", server.judge_pass(), {})
    server.state = lambda: {"regions": []}

    reset_judged()
    server.work_out_action = lambda full, prompt: None
    server.model_call = votes(["done", "done", "done"])
    check("reply still being classified: retried later", server.judge_pass(), {})
    check("not marked judged", "judged" in server.load_work()["items"]["w1"], False)
    server.work_out_action = fake_action

    reset_judged()
    real_judge = server.judge_goal
    def resumed(tr_):  # Robert resumes the item while its judge runs
        w = server.load_work(); w["items"]["w1"]["updated"] = 99; server.save_work(w)
        return real_judge(tr_)
    server.judge_goal = resumed
    server.model_call = votes(["done", "done", "done"])
    check("item resumed during judge is left alone", server.judge_pass(), {})
    check("resumed item still active", server.load_work()["items"]["w1"]["state"], "active")
    server.judge_goal = real_judge

    reset_judged()
    w = server.load_work()
    bad = dict(w["items"]["w1"], id="w0", title="Bad", sessions=[tr])
    w["items"] = {"w0": bad, "w1": w["items"]["w1"]}
    server.save_work(w)
    calls = iter([RuntimeError("vote timed out")])
    def flaky(rules, payload, schema, model="haiku", timeout=None):
        e = next(calls, None)
        if e:
            raise e
        return votes(["done"])(rules, payload, schema)
    server.model_call = flaky
    got = server.judge_pass()
    check("one failing item does not block the next", got.get("w1"), "done")

    print("\n".join(failures) or "all judge checks pass")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
