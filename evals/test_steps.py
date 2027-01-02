#!/usr/bin/env python3
"""Checks for steps.py with a fake spinoff: no cmux, no live state.

Usage: python3 evals/test_steps.py   (exit 0 when all pass)
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

STEPS = Path(__file__).resolve().parent.parent / "steps.py"
tmp = Path(tempfile.mkdtemp())
fake = tmp / "spinoff"
fake.write_text('#!/bin/sh\n[ -f "$FAIL" ] && { echo boom >&2; exit 1; }\necho "$1" >> "$LOG"\necho "spun off tab-$(wc -l < "$LOG" | tr -d " ") ($1)"\n')
fake.chmod(0o755)
checker = tmp / "checker"  # passes unless $BAD exists: then it prints that file, or dies when the file is empty
checker.write_text('#!/bin/sh\ncat > "$SEEN"\n[ -f "$BAD" ] || { echo \'{"problems": [], "unchecked": ["the live link"]}\'; exit 0; }\n[ -s "$BAD" ] && cat "$BAD" || { echo no login >&2; exit 1; }\n')
checker.chmod(0o755)
(tmp / "b.md").write_text("Goal: x\n")
env = {**os.environ, "OVERWORLD_HOME": str(tmp / "ow"), "OVERWORLD_SPINOFF": str(fake), "OVERWORLD_STEP_CHECK": str(checker), "SEEN": str(tmp / "seen"), "BAD": str(tmp / "bad"), "LOG": str(tmp / "log"), "FAIL": str(tmp / "fail")}


def run(*args, ok=True):
    r = subprocess.run([sys.executable, str(STEPS), *args], env=env, cwd=tmp, capture_output=True, text=True)
    assert (r.returncode == 0) == ok, (args, r.stdout, r.stderr)
    return r.stdout + r.stderr


def opened():
    return (tmp / "log").read_text().split() if (tmp / "log").is_file() else []


def waiting():
    code = f"import sys,json; sys.path.insert(0, {str(STEPS.parent)!r}); import steps; print(json.dumps(steps.waiting()))"
    return json.loads(subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout)


run("add", "p", "c", "C", "b.md", "--after", "zzz", ok=False)          # unknown dependency refused
run("add", "p", "a", "A", "b.md"); run("add", "p", "b", "B", "b.md")
run("add", "p", "c", "C", "b.md", "--after", "a,b")
assert opened() == [] and waiting() == []                              # nothing opens or shows before approval
run("start", "p"); assert opened() == ["A", "B"]
assert waiting() == [{"id": "p/c", "plan": "p", "title": "C", "on": ["tab-1", "tab-2"]}]
run("start", "p"); assert opened() == ["A", "B"]                       # a second start opens nothing twice
run("done", "p", "c", "x", ok=False)                                   # cannot finish before starting
run("done", "p", "a", " ", ok=False)                                   # proof required
run("done", "p", "a", "made a.txt"); assert opened() == ["A", "B"]     # c still waits on b
assert waiting()[0]["on"] == ["tab-2"]
(tmp / "fail").touch()
assert "stays queued" in run("done", "p", "b", "made b.txt", ok=False)  # tab failed to open
(tmp / "fail").unlink()
run("start", "p"); assert opened() == ["A", "B", "C"] and waiting() == []
brief = (tmp / "ow/handoffs/step-p-c.md").read_text()
assert "made a.txt" in brief and "made b.txt" in brief and "done p c" in brief
run("add", "p", "d", "D", "b.md", "--after", "c")
run("done", "p", "c", "made c"); assert opened() == ["A", "B", "C"]    # plan changed: needs a fresh yes
run("start", "p"); assert opened() == ["A", "B", "C", "D"]

# a closed tab is flagged on the second miss, followed if its session reopens elsewhere, and logged
def watch(tabs, plan="q"):
    code = f"import sys,json; sys.path.insert(0, {str(STEPS.parent)!r}); import steps; print(json.dumps([steps.watch({tabs!r}), steps.closed()]))"
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    return [[x for x in part if x["plan"] == plan] for part in json.loads(r.stdout)]


run("add", "q", "a", "QA", "b.md"); run("add", "q", "b", "QB", "b.md", "--after", "a"); run("add", "q", "c", "QC", "b.md", "--after", "b")
run("start", "q")
tab = json.loads((tmp / "ow/steps.json").read_text())["q"]["steps"]["a"]["surface"]
here, other = {"transcript": "/t/1.jsonl", "workspace": "w1"}, {"transcript": "/t/9.jsonl", "workspace": "w1"}
assert watch({tab: here}) == [[], []]
assert watch({"x": other}) == [[], []]                                  # one miss is not a close
assert watch({tab: here}) == [[], []] and watch({"x": other}) == [[], []]  # seen again: the count restarts
new, flagged = watch({"x": other})
assert new == [{"plan": "q", "id": "a", "title": "QA", "blocks": ["QB", "QC"]}] and flagged[0]["blocks"] == ["QB", "QC"]
assert watch({"x": other})[0] == []                                     # flagged once, not every check
assert watch({"y": here}) == [[], []]                                   # resumed by hand in another tab: flag clears
watch({"x": other}); assert len(watch({"x": other})[0]) == 1
run("done", "q", "a", "made it"); assert opened()[-1] == "QB"           # a closed step can still report done
events = [json.loads(l)["event"] for l in (tmp / "ow/steps-log.jsonl").read_text().splitlines() if json.loads(l)["plan"] == "q"]
assert events == ["opened", "closed", "reopened", "closed", "done", "opened"], events
run("drop", "q"); assert watch({})[1] == []

# a step that does not pass its check opens nothing until it passes or Robert accepts it
run("add", "r", "a", "RA", "b.md"); run("add", "r", "b", "RB", "b.md", "--after", "a"); run("add", "r", "c", "RC", "b.md", "--after", "b")
run("start", "r")
step = lambda sid: json.loads((tmp / "ow/steps.json").read_text())["r"]["steps"][sid]
run("accept", "r", "a", ok=False)                                       # nothing failed yet, so nothing to accept
(tmp / "bad").write_text('{"problems": ["a.txt is missing"], "unchecked": []}')
assert "a.txt is missing" in run("done", "r", "a", "made a.txt", ok=False)
assert opened()[-1] == "RA" and step("a")["state"] == "running" and step("a")["result"] is None
assert "Goal: x" in (tmp / "seen").read_text() and "made a.txt" in (tmp / "seen").read_text()
assert "did not pass" in run("list", "r")
(tmp / "bad").unlink()
assert "the live link" in run("done", "r", "a", "made a.txt again"); assert opened()[-1] == "RB"
assert "already done" in run("accept", "r", "a", ok=False) and "already done" in run("done", "r", "a", "again", ok=False)
(tmp / "bad").touch()
assert "no login" in run("done", "r", "b", "made b", ok=False); assert opened()[-1] == "RB"  # a check that cannot run is not a pass
run("accept", "r", "b"); assert opened()[-1] == "RC" and step("b")["result"] == "made b"
events = [json.loads(l)["event"] for l in (tmp / "ow/steps-log.jsonl").read_text().splitlines() if json.loads(l)["plan"] == "r"]
assert events == ["opened", "check failed", "done", "opened", "check failed", "accepted", "opened"], events
print("all pass")
