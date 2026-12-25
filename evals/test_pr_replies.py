#!/usr/bin/env python3
"""Checks for PR Replies routing and closing: fake cmux, GitHub and tabs, a temp work file.

Usage: python3 evals/test_pr_replies.py [--model]   (--model also runs the real job matcher on known pairs, about $0.01)
"""
import json, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server as s  # noqa: E402

TMP = Path(tempfile.mkdtemp())
s.WORK, s.CAPTURES, s.THREADS = TMP / "work.json", TMP / "captures", TMP / "threads.json"
URL = "https://github.com/o/r/pull/"
TITLES = {URL + "1": "feat(x): pick models for a run", URL + "2": "fix: compare same models", URL + "3": "fix: login button"}
STATES, LIVE, SENT, OPENED, CLOSED = {}, {}, [], [], []


def fake_open(command, cwd, title):
    OPENED.append((command, title))
    return "WS", f"SURF{len(OPENED)}"


def tab(surface, tr, **extra):
    return {"id": surface, "transcript": tr, "agent": "claude", "status": "idle", "needs": False, "subagents": [], "docked": False, "title": "t",
            "workspace": "WS", "cwd": "/", "action": {"kind": "none"}, "turn_at": "2026-01-01T00:00:00Z", **extra}


s.open_in_pr_space = fake_open
s.pr_info = lambda u: {"url": u, "title": TITLES.get(u, u), "body": "", "branch": "b", "base": "main", "mine": not u.endswith("/9")}
s.state = lambda: {"regions": [{"id": "WS", "title": s.PR_SPACE, "sessions": list(LIVE.values())}]}
s.gh = lambda *a: json.dumps({"state": STATES.get(a[2], "OPEN")})
s.checked_cmux = lambda *a: CLOSED.append(a) or ""
s.deliver_to_item = lambda item, text, key: SENT.append((item["id"], text)) or {"routed": "continued", "message": "", "surface": "x", "workspace": "WS"}
real_model, answer = s.model_call, {"job": "new", "confident": True, "reason": "r"}
s.model_call = lambda *a, **k: (dict(answer), 0)
NOTE = " A reviewer's comment on this PR needs Robert's decision."


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    FAILS.append(name) if not ok else None


FAILS = []
s.save_work({"seeded": True, "items": {}, "skip": [], "proposal": None})

for text, want in ((URL + "1" + NOTE, True), (URL + "1#issuecomment-5 what now?", True), (URL + "1 make the updates and re request review", True),
                   ("new reviewer comment on " + URL + "1", True), ("after " + URL + "7 see " + URL + "1#issuecomment-5", True),
                   (URL + "1 fix the conflicts", False), ("fix the login page", False)):
    check(f"is a PR reply = {want}: {text[-40:]}", (s.pr_reply_url(text) == URL + "1") == want)

r1 = s.capture(URL + "1" + NOTE)
check("first comment opens a tab", r1["routed"] == "new" and len(OPENED) == 1 and OPENED[0][1] == "pick models for a run")
try:
    s.capture(URL + "1" + NOTE)
    check("second comment while starting is refused", False)
except RuntimeError as e:
    check("second comment while starting is refused", "still starting" in str(e))
tr1 = TMP / "one.jsonl"
tr1.write_text('{"type":"user"}\n' + json.dumps({"type": "pr-link", "prUrl": URL + "4"}, separators=(",", ":")) + "\n")
LIVE["1"] = tab("SURF1", str(tr1))
r = s.capture(URL + "1" + NOTE)
check("same PR goes to its tab", r["routed"] == "continued" and SENT[-1][0] == r1["job"] and len(OPENED) == 1)
answer.update(job=r1["job"])
r = s.capture(URL + "2" + NOTE)
check("related PR goes to the same tab and is remembered", r["routed"] == "continued" and URL + "2" in s.load_work()["items"][r1["job"]]["prs"])
answer.update(confident=False)
r = s.capture(URL + "4" + NOTE)
check("a PR the tab opened goes to it without the model", r["reason"].startswith("that tab"))
r3 = s.capture(URL + "3" + NOTE)
check("an unsure match opens its own tab", r3["routed"] == "new" and len(OPENED) == 2)
tr3 = TMP / "three.jsonl"
tr3.write_text("")
LIVE["3"] = tab("SURF2", str(tr3))
s.attach_pr_tabs(s.state())

def age_jobs():
    w = s.load_work()
    for i in w["items"].values():
        i["updated"] = 0
    s.save_work(w)


age_jobs()
STATES.update({URL + "1": "MERGED", URL + "2": "MERGED", URL + "3": "MERGED"})
LIVE["3"]["needs"] = True
s.close_merged_jobs()
check("one PR of the job still open: tab stays", not any("SURF1" in c for c in CLOSED))
check("all merged but it asks Robert something: tab stays", not any("SURF2" in c for c in CLOSED))
STATES[URL + "4"] = "CLOSED"
LIVE["1"]["subagents"] = [{"status": "running"}]
s.close_merged_jobs()
check("a helper still running: tab stays", not CLOSED)
LIVE["1"]["subagents"] = []
LIVE["1"]["turn_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
s.close_merged_jobs()
check("replied a moment ago: tab stays", not CLOSED)
LIVE["1"]["turn_at"] = "2026-01-01T00:00:00Z"
s.capture(URL + "1" + NOTE)
s.close_merged_jobs()
check("a comment was just delivered: tab stays", not CLOSED)
age_jobs()
s.close_merged_jobs()
check("all merged and quiet: tab closes, job done", [c for c in CLOSED if "SURF1" in c] and s.load_work()["items"][r1["job"]]["state"] == "done"
      and not any("SURF2" in c for c in CLOSED))
check("the closed job remembers the PR its tab opened", URL + "4" in s.load_work()["items"][r1["job"]]["prs"])
s.capture(URL + "4" + NOTE)
check("a later comment reopens the job", s.load_work()["items"][r1["job"]]["state"] == "active")

def pr(n, base="dev", body="", repo="o/r", state="OPEN", review=None):
    return {"url": f"https://github.com/{repo}/pull/{n}", "number": n, "title": f"fix(a): t{n}", "body": body, "state": state, "isDraft": False, "createdAt": f"2026-01-{n:02}",
            "baseRefName": base, "headRefName": f"b{n}", "reviewDecision": review, "repository": {"nameWithOwner": repo}, "commits": {"nodes": []}}


rows = s.pr_tree([pr(5, body="names o/r#2", repo="o/web"), pr(4, base="b1", body="after #2"), pr(3, body="see #1"), pr(2, body="from #1"), pr(1, body="later: #2 #3")])
check("tree: order, depth and links", [(r["number"], r["depth"], r["link"], r["waits"]) for r in rows] ==
      [(1, 0, None, False), (2, 1, "came from", False), (5, 2, "came from", False), (3, 1, "came from", False), (4, 1, "built on", True)])
rows = s.pr_tree([pr(1, state="MERGED"), pr(2, base="b1", review="APPROVED")])
check("tree: nothing to wait for once the one below merged", rows[1]["waits"] is False and [r["status"] for r in rows] == ["merged", "approved"])
rows = s.pr_tree([pr(1, base="b2"), pr(2, base="b1", body="#1")])
check("tree: PRs based on each other still show once each", sorted(r["number"] for r in rows) == [1, 2])

rows = s.pr_tree([pr(1, state="CLOSED"), {**pr(2), "headRefName": "b1"}, pr(3, base="b1")])
check("tree: a reused branch hangs from the open PR", next(r for r in rows if r["number"] == 3)["parent"] == 2)
rows = s.pr_tree([{**pr(1, base="main"), "headRefName": "x-dev"}, pr(2, base="x-dev")])
check("tree: a release PR from a shared branch is not a parent", all(r["depth"] == 0 for r in rows))
rows = s.pr_tree([pr(1), pr(2, repo="o/web", body="step #1, colour &#1; and o/other#1")])
check("tree: a bare or foreign #1 does not link across repos", all(r["depth"] == 0 for r in rows))

if "--model" in sys.argv:
    s.model_call = real_model
    info = {n: json.loads(s.subprocess.run(["gh", "pr", "view", str(n), "-R", "peek-tech/" + repo, "--json", "url,title,body,headRefName,baseRefName"],
                                           capture_output=True, text=True).stdout)
            for n, repo in ((634, "apps-discovery-backend"), (638, "apps-discovery-backend"), (639, "apps-discovery-backend"), (1386, "apps-frontend-monorepo"),
                            (264, "aeo-impact-dashboard"), (239, "aeo-impact-dashboard"), (5, "apps-locker"))}
    job = lambda i, n: {"id": i, "title": info[n]["title"], "goal": f"Reviewer comments on \"{info[n]['title']}\" and its related PRs are settled and the PRs merge.",
                        "prs": {info[n]["url"]: info[n]["title"]}, "state": "active", "sessions": []}
    w = {"items": {"w1": job("w1", 634), "w2": job("w2", 264)}}
    for n, want in ((638, "w1"), (1386, "w1"), (639, None), (239, None), (5, None)):
        d = info[n]
        got, why = s.pr_job(w, {"url": d["url"], "title": d["title"], "body": d["body"][:1200], "branch": d["headRefName"], "base": d["baseRefName"]})
        print(f"model {n} {d['title'][:60]!r}: {got and got['id']} (expected {want}) {why}")

print(f"{len(FAILS)} failed")
sys.exit(bool(FAILS))
