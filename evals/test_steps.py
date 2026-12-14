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
(tmp / "b.md").write_text("Goal: x\n")
env = {**os.environ, "OVERWORLD_HOME": str(tmp / "ow"), "OVERWORLD_SPINOFF": str(fake), "LOG": str(tmp / "log"), "FAIL": str(tmp / "fail")}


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
print("all pass")
