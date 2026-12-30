#!/usr/bin/env python3
"""Checks for the blocker recheck on a temp store and synthetic transcripts: no live state, GitHub, Slack or model calls.

Usage: python3 evals/test_recheck.py   (exit 0 when all pass)
"""
import json, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import recheck, server  # noqa: E402

failures = []
PR = "https://github.com/acme/app/pull/12"
SENT = 1798000000
LINK = f"https://acme.slack.com/archives/D01/p{SENT}123456"


def check(name, got, want):
    if got != want:
        failures.append(f"{name}: got {got!r}, want {want!r}")


def pr(state="OPEN", review=None):
    return {"number": 12, "state": state, "mergedAt": "2026-12-20T10:00:00Z", "closedAt": "2026-12-20T10:00:00Z", "reviewDecision": review,
            "reviews": {"nodes": [{"submittedAt": "2026-12-20T09:00:00Z", "author": {"login": "sam"}}] if review == "APPROVED" else []}}


def wait(kind="pr", until="merged", **kw):
    return {"kind": kind, "what": kw.get("what", "PR #12 to merge"), "pr": PR if kind == "pr" else "", "until": until, "who": kw.get("who", "")}


def main():
    d = Path(tempfile.mkdtemp())
    recheck.FILE = d / "recheck.json"

    # pull requests
    check("open PR is not news", recheck.pr_news(wait(), pr()), None)
    check("merged PR", recheck.pr_news(wait(), pr("MERGED"))["text"], "PR #12 merged")
    check("closed is not called merged", recheck.pr_news(wait(), pr("CLOSED"))["text"], "PR #12 closed without merging")
    check("approval does not settle a merge", recheck.pr_news(wait(), pr(review="APPROVED")), None)
    check("approval settles a review", recheck.pr_news(wait(until="approved"), pr(review="APPROVED"))["text"], "PR #12 approved by sam")

    check("a repo without required reviews", bool(recheck.pr_news(wait(until="approved"), {**pr(review="APPROVED"), "reviewDecision": None})), True)
    check("an approval older than the reply", recheck.pr_news(wait(until="approved"), pr(review="APPROVED"), server._epoch("2026-12-20T09:30:00Z")), None)

    # Slack finds are believed only when Slack's own answer backs them
    find = {"found": True, "link": LINK, "quote": "the key is stored and live", "says": "Ana stored the key"}
    seen = f'Message: "The key is stored, and live." {LINK}'
    check("backed find", (recheck.confirm_slack(find, seen, SENT - 60) or {}).get("text"), "Ana stored the key")
    check("quote not in Slack's answer", recheck.confirm_slack({**find, "quote": "I made this up entirely"}, seen, SENT - 60), None)
    check("message older than the reply", recheck.confirm_slack(find, seen, SENT + 60), None)
    check("link not in Slack's answer", recheck.confirm_slack({**find, "link": LINK.replace("123456", "999999")}, seen, SENT - 60), None)
    check("a link that only contains a permalink", recheck.confirm_slack({**find, "link": "javascript:alert(1)#" + LINK}, seen, SENT - 60), None)
    check("escaped characters still match", bool(recheck.confirm_slack({**find, "quote": "Q&A is stored now"}, f"Q&amp;A is stored now {LINK}", SENT - 60)), True)
    check("not found", recheck.confirm_slack({**find, "found": False}, seen, SENT - 60), None)

    # a PR the session never linked is never looked up
    call = lambda waits, other=(): lambda rules, payload, schema, model=None: ({"waits": waits, "other": list(other)}, 0.0)
    row, _ = recheck.find_waits(call([wait()]), "", "r", [])
    check("unknown PR goes to other", (row["waits"], row["other"]), ([], ["PR #12 to merge"]))

    # the search gaps grow
    row = {"waits": [wait("reply_from", "")], "news": {}, "searched": []}
    check("too soon for Slack", recheck.slack_due(row, 1000, 1000 + 1700), False)
    check("first search", recheck.slack_due(row, 1000, 1000 + 1800), True)
    check("second waits 2 hours", recheck.slack_due({**row, "searched": [5000]}, 1000, 5000 + 7000), False)
    check("later ones once a day", recheck.slack_due({**row, "searched": [1, 2, 3, 4, 5000]}, 1000, 5000 + 86399), False)
    check("a PR wait never searches Slack", recheck.slack_due({**row, "waits": [wait()]}, 0, 1e9), False)

    # a whole pass
    tr = d / "s.jsonl"
    long = f"PR {PR} waits on Sam. " + "x" * 400
    say = lambda t: json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": t}]}}, separators=(",", ":")) + "\n"
    inside = json.dumps({"type": "progress", "data": json.loads(say("y" * 400))}, separators=(",", ":")) + "\n"  # a subagent's reply is not the session's
    tr.write_text(say(long) + inside + say("Notes saved."))
    check("short closing note keeps the reply before it", recheck.reply_before(str(tr), "Notes saved."), long)
    check("a long reply stands alone", recheck.reply_before(str(tr), long), "")
    s = {"transcript": str(tr), "turn_at": "2026-12-19T10:00:00Z", "full": "Notes saved.", "agent": "claude", "turn_role": "assistant", "status": "idle", "title": "T"}
    now = server._epoch(s["turn_at"]) + 90000
    k = recheck.key(s["transcript"], s["turn_at"], s["full"])
    reads, slacked = [], []
    waits = call([wait(), wait("reply_from", "", what="Ana to store the key", who="Ana")], ["Your pick on the color"])
    def counted(*a, **kw):
        reads.append(1)
        return waits(*a, **kw)
    def slack(claude, w, after):
        slacked.append(w["who"])
        return None, 0.0
    go = lambda sess, states, at=now, sl=slack: recheck.one_pass([sess], counted, "claude", server._epoch, lambda urls: states, sl, at)
    go({**s, "status": "working"}, {})
    go({**s, "turn_role": "user"}, {})
    check("busy or answered sessions are left alone", (reads, recheck.load()), ([], {}))
    go(s, {PR: pr()})
    check("nothing yet", (len(reads), slacked, recheck.view(recheck.load()[k])), (1, ["Ana"], None))
    go(s, {PR: pr("MERGED")}, now + 60)
    v = recheck.view(recheck.load()[k])
    check("merge shows, the rest stays listed", ([n["text"] for n in v["news"]], v["left"]), (["PR #12 merged"], ["Ana to store the key", "Your pick on the color"]))
    check("one read per reply, no early second search", (len(reads), slacked), (1, ["Ana"]))
    recheck.hide(k)
    check("hidden", recheck.view(recheck.load()[k]), None)
    recheck.hide(k, undo=True)
    check("undo", bool(recheck.view(recheck.load()[k])), True)
    recheck.hide(k)
    go(s, {}, now + 8000, lambda c, w, a: ({"text": "Ana stored the key", "at": "2026-12-20T12:00:00Z", "url": LINK, "quote": "q"}, 0.0))
    check("something new shows again", len(recheck.view(recheck.load()[k])["news"]), 2)
    full = recheck.load() | {"other": {"waits": [wait("reply_from", "")] * 2, "other": [], "news": {}, "searched": [now] * (recheck.SLACK_DAY // 2), "turn_at": now}}
    del full[k]
    recheck.save(full)
    slacked.clear()
    go(s, {})
    check("the daily limit counts every search", slacked, [])
    def broken(*a):
        raise RuntimeError("Slack search never reached Slack")
    recheck.FILE.unlink()
    go(s, {PR: pr("MERGED")}, now, broken)
    check("a failed search is retried, not counted", (recheck.load()[k]["searched"], recheck.slack_due(recheck.load()[k], 0, now + 1801)), ([], True))
    check("a Slack failure keeps the GitHub news", len(recheck.view(recheck.load()[k])["news"]), 1)

    print("\n".join(failures) or "all recheck checks pass")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
