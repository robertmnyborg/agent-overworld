#!/usr/bin/env python3
"""Which tab is MAIN and which is a spin-off, keyed by Claude session id (cmux tab ids change on relaunch).

  spinoff_role.py register <child session> <child tab id> <job title> <brief>   (spinoff.sh, run in the parent)
  spinoff_role.py tell-main <text|->      from a spin-off: hand something to the MAIN session
  spinoff_role.py done <summary|->        from a spin-off: report to MAIN, mark this tab "✅"
  spinoff_role.py hook                    UserPromptSubmit: remind a spin-off of its scope
One file per spin-off: ~/.overworld/spinoffs/<session id>.json. The status line reads the same file.
"""
import json, os, re, subprocess, sys
from pathlib import Path

import cmux2
from tab_marks import clean  # titles without the 🔄 / 🚨 status mark

ROLES = Path(os.environ.get("SPINOFF_ROLES", Path.home() / ".overworld" / "spinoffs"))
CMUX = cmux2.COMPAT
MAIN, CHILD, DONE = "MAIN: ", "🧵 ", "✅ "
ME = f"python3 {Path(__file__).resolve()}"


def cmux(*args):
    out = subprocess.run([CMUX, *args], capture_output=True, text=True, timeout=15, env={**os.environ, "CMUX_QUIET": "1"})
    if out.returncode:
        sys.exit(f"cmux {args[0]} failed: {(out.stderr or out.stdout).strip()[:300]}")
    return out.stdout


def load(session):
    f = ROLES / f"{session}.json"
    return json.loads(f.read_text()) if f.exists() else None


def save(role):
    ROLES.mkdir(parents=True, exist_ok=True)
    f = ROLES / f"{role['session']}.json"
    tmp = f.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(role, ensure_ascii=False, indent=1))
    tmp.replace(f)


def open_tabs():
    """Tab id -> (workspace id, title) for every tab open now."""
    tree = json.loads(cmux("--json", "--id-format", "both", "tree", "--all"))
    return {s["id"]: (w["id"], clean(s["title"])) for win in tree["windows"] for w in win["workspaces"] for p in w["panes"] for s in p["surfaces"]}


def tab_of(session, tabs):
    """The open tab a session runs in, or None when it is closed."""
    rec = cmux2.claude_sessions().get(session) or {}
    return rec.get("surfaceId") if rec.get("surfaceId") in tabs else None


def rename(tab, tabs, title):
    cmux("rename-tab", "--workspace", tabs[tab][0], "--surface", tab, "--", title)


def bare(title):
    for mark in (MAIN, CHILD, DONE):
        title = title.removeprefix(mark)
    return title


def register(child, child_tab, job, brief):
    parent = os.environ["CLAUDE_CODE_SESSION_ID"]
    tabs, up = open_tabs(), load(parent)
    if up:  # a spin-off of a spin-off still answers to the one MAIN
        main, main_title = up["main"], up["main_title"]
    else:
        tab = os.environ["CMUX_TUI_TERMINAL_ID"]
        main, main_title = parent, bare(tabs[tab][1])
        rename(tab, tabs, MAIN + main_title)
    rename(child_tab, tabs, CHILD + bare(job))
    save({"session": child, "job": bare(job), "main": main, "main_title": main_title, "brief": brief, "done": False})


def mine():
    role = load(os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    return role or sys.exit("this session is not a registered spin-off")


def tell_main(role, text):
    tab = tab_of(role["main"], open_tabs())
    if not tab:
        sys.exit(f"MAIN ({role['main_title']}) is not open, nothing was sent. Tell Robert, and handle it here if he agrees.")
    out = cmux("agent", "message", tab, "--from", f"Spin-off: {role['job']}", "--", text)
    if re.search(r'"state":\s*"held"', out):  # cmux 2.0 holds agent messages between workspaces until a person allows them
        print(f"HELD, not delivered yet: MAIN ({role['main_title']}) is in another workspace. Tell Robert to approve it in cmux, on MAIN's tab.")
    elif re.search(r'"state":\s*"queued"', out):
        print(f"queued for MAIN: {role['main_title']}. It arrives at that session's next pause, if it was started in cmux 2.0.")
    else:
        print(f"sent to MAIN: {role['main_title']}")


def done(role, summary):
    tell_main(role, f"Spin-off finished: {role['job']}. You own its follow-ups now. Brief: {role['brief']}\n{summary}")
    role["done"] = True
    save(role)
    tabs = open_tabs()
    tab = tab_of(role["session"], tabs)
    if tab:
        rename(tab, tabs, DONE + role["job"])


def hook():
    role = load(json.load(sys.stdin).get("session_id", ""))
    if not role:
        return
    head = f"This tab is a spin-off of MAIN \"{role['main_title']}\". Its one job: {role['job']} (brief: {role['brief']})."
    send = f"run `{ME} tell-main - <<'MSG'` with Robert's words and the context MAIN needs"
    if role["done"]:
        rule = (f"That job is finished, so take no new work here. For a new request or edit, {send}, then tell Robert in one line "
                "that it went to MAIN. Questions about what this session did can be answered here.")
    else:
        rule = (f"Work on that job, including questions, edits and approvals for it. If a request is clearly outside it, do not do it: {send}, "
                "then tell Robert in one line that it went to MAIN. If you cannot tell, treat it as in scope. When the brief's \"Done means\" is met "
                f"and nothing waits on Robert here, run `{ME} done - <<'MSG'` with the result and any open items.")
    text = f"{head} {rule} Exceptions: if Robert says to do it here, do it here. Messages from MAIN are in scope."
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "register":
        register(*args)
    elif cmd == "hook":
        hook()
    elif cmd in ("tell-main", "done"):
        text = sys.stdin.read() if args == ["-"] else " ".join(args)
        if not text.strip():
            sys.exit("empty message, nothing sent")
        (done if cmd == "done" else tell_main)(mine(), text.strip())
    else:
        sys.exit(__doc__)
