#!/usr/bin/env python3
"""Run an approved plan's steps in dependency order, one Claude tab per step.

  steps.py add <plan> <id> "<tab title>" <brief.md> [--after id,id]   queue a step (opens nothing)
  steps.py start <plan>                                               Robert approved the plan: open every step that waits on nothing
  steps.py done <plan> <id> "<what was produced and the proof>"       run by the step's own session; a separate read-only session checks it, and only a pass opens the steps this unblocks
  steps.py accept <plan> <id>                                         Robert said to go on although the check did not pass
  steps.py list [plan]
  steps.py drop <plan>                                                forget a plan (open tabs stay open)

A step whose tab closes before it reports done is marked closed: the Overworld server sends a notification and shows it with Reopen.
State lives in ~/.overworld/steps.json; every open, check, finish and close is logged to ~/.overworld/steps-log.jsonl. The map draws each waiting step next to the session it waits on.
Each step is told to work in the folder `add` was called from. Tabs open through spinoff.sh, so run start and done inside a cmux terminal.
"""
import argparse, fcntl, json, os, re, subprocess, sys, time
from contextlib import contextmanager
from pathlib import Path

HOME = Path(os.environ.get("OVERWORLD_HOME", Path.home() / ".overworld"))
STEPS = HOME / "steps.json"
LOG = HOME / "steps-log.jsonl"
CHECK = os.environ.get("OVERWORLD_STEP_CHECK", str(Path(__file__).resolve().parent / "step_check.py"))
SPINOFF = os.environ.get("OVERWORLD_SPINOFF", str(Path(__file__).resolve().parent / "spinoff.sh"))


def load():
    return json.loads(STEPS.read_text()) if STEPS.is_file() else {}


@contextmanager
def locked():
    """Two steps can finish at the same moment; the lock keeps a shared dependent from opening twice."""
    HOME.mkdir(parents=True, exist_ok=True)
    with open(HOME / "steps.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        plans = load()
        yield plans
        save(plans)


def save(plans):
    tmp = STEPS.with_suffix(".tmp")
    tmp.write_text(json.dumps(plans, indent=1))
    tmp.replace(STEPS)


def log(event, plan, sid, step, **more):
    with LOG.open("a") as f:
        f.write(json.dumps({"at": time.time(), "event": event, "plan": plan, "step": sid, "title": step["title"], "surface": step["surface"], **more}) + "\n")


def fail(msg):
    sys.exit(f"steps: {msg}")


def add(a):
    brief = Path(a.brief).resolve()
    if not brief.is_file():
        fail(f"brief not found: {brief}")
    for name in (a.plan, a.id):
        if not re.fullmatch(r"[\w-]+", name):
            fail(f"use letters, digits, - and _ only: {name}")
    with locked() as plans:
        plan = plans.setdefault(a.plan, {"approved": None, "steps": {}})
        if a.id in plan["steps"]:
            fail(f"{a.plan}/{a.id} already exists")
        # a step can only wait on one already queued, so a plan can never wait on itself in a circle
        after = [x for x in a.after.split(",") if x]
        missing = [x for x in after if x not in plan["steps"]]
        if missing:
            fail(f"add these first: {', '.join(missing)}")
        plan["steps"][a.id] = {"title": a.title, "brief": str(brief), "cwd": os.getcwd(), "after": after,
                               "state": "waiting", "surface": None, "result": None}
        plan["approved"] = None  # a changed plan needs a fresh yes
    print(f"queued {a.plan}/{a.id}" + (f" after {', '.join(after)}" if after else ""))


def write_brief(plan_name, plan, sid):
    """The step's own brief, what the steps before it produced, and how to report that it finished."""
    step = plan["steps"][sid]
    before = "".join(f"- {plan['steps'][x]['title']}: {plan['steps'][x]['result']}\n" for x in step["after"])
    out = HOME / "handoffs" / f"step-{plan_name}-{sid}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(Path(step["brief"]).read_text().rstrip() + f"\n\nWork in this folder: {step['cwd']}\n"
                   + (f"\n## What the earlier steps produced\n{before}" if before else "")
                   + "\n## When this step is finished\nOnly after the Done means line holds and you have proof, run this with a 10-minute Bash timeout (600000). "
                     "A separate session that cannot change anything checks your result against this brief. If it passes, the steps that wait on this one open. "
                     "If it finds problems, fix them and run it again. If you can show a problem is wrong, or the check fails twice, stop and tell Robert what it said; "
                     "only he can accept a step that did not pass. If you are stuck or need Robert, do not run it: say what you need.\n\n"
                     f"    {Path(__file__).resolve()} done {plan_name} {sid} \"<what you produced, with paths or links, and the proof>\"\n")
    return out


def open_ready(name, plan, plans):
    steps = plan["steps"]
    for sid, s in steps.items():
        if s["state"] != "waiting" or any(steps[x]["state"] != "done" for x in s["after"]):
            continue
        run = subprocess.run([SPINOFF, s["title"], str(write_brief(name, plan, sid))], cwd=s["cwd"], capture_output=True, text=True)
        m = re.search(r"^spun off (\S+)", run.stdout, re.M)
        if run.returncode or not m:
            fail(f"could not open {name}/{sid}; it stays queued, run `steps.py start {name}` to retry. {run.stderr.strip()}")
        s.update(state="running", surface=m[1], started=time.time())
        log("opened", name, sid, s)
        save(plans)  # saved per tab: a later failure must not reopen this one
        print(f"opened {name}/{sid} ({s['title']})")


def plan_of(plans, name):
    return plans.get(name) or fail(f"no plan named {name}")


def start(a):
    with locked() as plans:
        plan = plan_of(plans, a.plan)
        plan["approved"] = plan["approved"] or time.time()
        save(plans)
        open_ready(a.plan, plan, plans)


def started(plans, a):
    step = plan_of(plans, a.plan)["steps"].get(a.id) or fail(f"no step {a.id} in {a.plan}")
    if step["state"] == "waiting":
        fail(f"{a.plan}/{a.id} has not started")
    if step["state"] == "done":  # also when Robert accepted it while a check was still running
        fail(f"{a.plan}/{a.id} is already done")
    return step


def check(a, step, report):
    """(problems, what could not be checked, cost) from a session that did not do the work."""
    brief = HOME / "handoffs" / f"step-{a.plan}-{a.id}.md"
    run = subprocess.run([CHECK, step["cwd"]], input=f"# The brief\n\n{brief.read_text()}\n\n# The agent's report\n\n{report}\n", capture_output=True, text=True)
    if run.returncode:
        return [f"The check could not run ({run.stderr.strip()[-500:]})"], [], None
    out = json.loads(run.stdout)
    return out["problems"], out["unchecked"], out.get("cost")


def finish(a, plans, event, **more):
    plan = plans[a.plan]
    step = plan["steps"][a.id]
    step.update(state="done", result=step["report"], finished=time.time())
    log(event, a.plan, a.id, step, **more)
    save(plans)
    print(f"done {a.plan}/{a.id}")
    if plan["approved"]:
        open_ready(a.plan, plan, plans)
    else:
        print("the plan changed since it was approved; nothing new opens until `start`")


def done(a):
    report = a.result.strip()
    if not report:
        fail("say what was produced and the proof")
    step = started(load(), a)
    print("checking; this can take a few minutes", flush=True)
    problems, unchecked, cost = check(a, step, report)  # outside the lock: other steps can finish meanwhile
    with locked() as plans:
        step = started(plans, a)
        step.update(report=report, problems=problems, unchecked=unchecked)
        if unchecked:
            print("not checked:\n" + "".join(f"- {x}\n" for x in unchecked), end="")
        if not problems:
            return finish(a, plans, "done", cost=cost)
        log("check failed", a.plan, a.id, step, problems=problems, cost=cost)
    fail(f"{a.plan}/{a.id} did not pass, so nothing new opens:\n" + "\n".join(f"- {x}" for x in problems))


def accept(a):
    with locked() as plans:
        if not started(plans, a).get("problems"):
            fail(f"{a.plan}/{a.id} has no failed check to accept")
        finish(a, plans, "accepted")


def show(a):
    for name, plan in load().items():
        if a.plan in (None, name):
            print(f"{name}{'' if plan['approved'] else ' (not approved)'}")
            for sid, s in plan["steps"].items():
                print(f"  {s['state']:8} {sid}  {s['title']}" + (f"  after {', '.join(s['after'])}" if s["after"] else "")
                      + ("  (did not pass its check)" if s["state"] != "done" and s.get("problems") else ""))


def stop(name):
    with locked() as plans:
        for sid, s in plans.pop(name)["steps"].items():
            if s["state"] != "done":
                log("stopped", name, sid, s)
    return {"stopped": name}


def drop(a):
    plan_of(load(), a.plan)
    stop(a.plan)
    print(f"dropped {a.plan}")


def waiting():
    """For the map: each waiting step of an approved plan, with the open tabs it waits on."""
    out = []
    for name, plan in load().items():
        steps = plan["steps"]
        for sid, s in steps.items():
            on = [steps[x]["surface"] for x in s["after"] if steps[x]["state"] == "running"]
            if plan["approved"] and s["state"] == "waiting" and on:
                out.append({"id": f"{name}/{sid}", "plan": name, "title": s["title"], "on": on})
    return out


def blocked_by(plan, sid):
    """Titles of the waiting steps that cannot start until this one finishes, directly or further down."""
    hit = {sid}
    for x, s in plan["steps"].items():  # steps are stored after the ones they wait on
        if hit & set(s["after"]):
            hit.add(x)
    return [s["title"] for x, s in plan["steps"].items() if x in hit and x != sid and s["state"] == "waiting"]


def active():
    return any(s["state"] in ("running", "closed") for p in load().values() for s in p["steps"].values())


def watch(tabs):
    """Compare running steps with the open tabs ({surface: {transcript, workspace}}); returns the steps found closed just now.

    A tab must be missing on two checks in a row, because cmux briefly lists fewer tabs while it moves or restores them.
    A session reopened in another tab is followed there, so resuming it by hand clears the flag too."""
    closed = []
    with locked() as plans:
        for name, plan in plans.items():
            for sid, s in plan["steps"].items():
                if s["state"] not in ("running", "closed"):
                    continue
                here = s["surface"] if s["surface"] in tabs else next(
                    (t for t, v in tabs.items() if v["transcript"] and v["transcript"] == s.get("transcript")), None)
                if here:
                    s.update(surface=here, workspace=tabs[here]["workspace"], transcript=tabs[here]["transcript"] or s.get("transcript"), missed=0)
                    if s["state"] == "closed":
                        s["state"] = "running"
                        log("reopened", name, sid, s)
                elif s["state"] == "running":
                    s["missed"] = s.get("missed", 0) + 1
                    if s["missed"] >= 2:
                        s.update(state="closed", closed=time.time())
                        log("closed", name, sid, s)
                        closed.append({"plan": name, "id": sid, "title": s["title"], "blocks": blocked_by(plan, sid)})
    return closed


def closed():
    """For the map: every step whose tab closed before it finished."""
    return [{"plan": name, "id": sid, "title": s["title"], "at": s["closed"], "blocks": blocked_by(plan, sid)}
            for name, plan in load().items() for sid, s in plan["steps"].items() if s["state"] == "closed"]


def moved_to(name, sid, surface):
    """The closed step is running again in this tab."""
    with locked() as plans:
        s = plans[name]["steps"][sid]
        s.update(state="running", surface=surface, missed=0)
        log("reopened", name, sid, s)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    for name, fn, args in (("add", add, ["plan", "id", "title", "brief"]), ("start", start, ["plan"]),
                           ("done", done, ["plan", "id", "result"]), ("accept", accept, ["plan", "id"]), ("list", show, []), ("drop", drop, ["plan"])):
        c = sub.add_parser(name)
        c.set_defaults(fn=fn)
        for x in args:
            c.add_argument(x)
        if name == "add":
            c.add_argument("--after", default="")
        if name == "list":
            c.add_argument("plan", nargs="?")
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
