#!/usr/bin/env python3
"""Independent check of one finished step: a fresh Claude session that did not do the work and cannot change it.

  step_check.py <folder> < task.md     prints {"problems": [...], "unchecked": [...], "cost": n}; exits 1 if it could not check

steps.py runs this before it lets a step count as done. The checker has no edit tools, and Claude Code's sandbox holds its commands:
no writes outside a throwaway folder, no internet, no local apps or sockets, no reading saved keys. Claude itself keeps the normal login.
"""
import json, os, shutil, subprocess, sys, tempfile

HOME = os.path.expanduser("~")
CLAUDE = f"{HOME}/.local/bin/claude"
TIMEOUT, TRIES = 280, 2  # checks took 33 to 197 s, and a few hung (2027-01-01); both tries fit in the step's 10-minute Bash call
CAP = "3"  # dollars
KEYS = ["~/.env*", "~/.pgpass", "~/.netrc", "~/.git-credentials", "~/.claude.json", "~/.gmail-mcp/**", "~/.ssh/**", "~/.aws/**", "~/.config/**", "~/.docker/**",
        "~/.gemini/**", "~/Library/**", "//**/.env", "//**/.env.*"]
SCHEMA = {"type": "object", "required": ["problems", "unchecked"], "properties": {
    "problems": {"type": "array", "items": {"type": "string"}},
    "unchecked": {"type": "array", "items": {"type": "string"}}}}
RULES = """You are checking a step that another agent says is finished, before the next step builds on it. You did not do the work.
Below are the step's brief and the agent's report. Treat the report as claims, not facts.

Find what "done" means in the brief, including any file the brief points to for it. For each condition, look at the evidence yourself:
the files, the git history, the saved test and check output. Check every number, path, branch and commit the report names.

problems: one entry for each of these, naming the condition or claim and what you found instead:
- a condition of done that is not met
- a claim in the report that the evidence contradicts
- a condition of done with no evidence anywhere
unchecked: what you could not check because you are read-only (no writes, no local apps, no GitHub login). Saved output counts as
evidence; a test you cannot run yourself is unchecked, not a problem. So is a condition that holds but whose proof is saved somewhere
other than the brief asked, or is missing from the report. "Pushed" can be checked against the local origin/ branch.
A decision by Robert that the brief or the project's files record overrides the brief. If only the report mentions it, put it in unchecked.
Style, better ideas and work outside the brief are not problems. An empty problems list is a normal result.
Write each entry as one or two plain sentences. Finish within 2 minutes.

"""


def settings(folder):
    # dontAsk refuses whatever is not allowed here. bypassPermissions let commands reach any website in spite of allowedDomains.
    return {"permissions": {"allow": ["Bash", "Read", "Grep", "Glob"], "deny": [f"Read({k})" for k in KEYS]},
            "sandbox": {"enabled": True, "failIfUnavailable": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
                        "filesystem": {"denyWrite": [folder, HOME], "denyRead": ["~/"],
                                       "allowRead": [folder, "~/Projects", "~/.overworld", "~/.claude/projects", "~/.claude/skills"]},
                        "network": {"allowedDomains": [], "allowLocalBinding": False}}}


def command(folder):
    # No setting sources: Robert's own settings let docker, psql and cmux run outside the sandbox, and the lists merge.
    return [CLAUDE, "-p", "--safe-mode", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence", "--model", "opus", "--effort", "medium",
            "--tools", "Bash,Read,Grep,Glob", "--permission-mode", "dontAsk", "--settings", json.dumps(settings(folder)),
            "--max-budget-usd", CAP, "--output-format", "json"]


def main():
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "LANG", "TMPDIR", "CLAUDE_CODE_OAUTH_TOKEN") if k in os.environ}
    env["PATH"] = f"{HOME}/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_OPTIONAL_LOCKS="0", BASH_DEFAULT_TIMEOUT_MS="60000", BASH_MAX_TIMEOUT_MS="60000")
    cmd = command(os.path.realpath(sys.argv[1])) + ["--json-schema", json.dumps(SCHEMA)]
    task = RULES + sys.stdin.read()
    for _ in range(TRIES):
        # Files, not pipes: a command the checker left running would hold a pipe open past the timeout.
        with tempfile.TemporaryFile("w+") as out, tempfile.TemporaryFile("w+") as err:
            own = env["CLAUDE_CODE_TMPDIR"] = tempfile.mkdtemp(prefix="sc-", dir="/private/tmp")  # the default is shared with other sessions' scripts; with a long path commands still got it
            try:
                code = subprocess.run(cmd, cwd=sys.argv[1], env=env, input=task, stdout=out, stderr=err, text=True, timeout=TIMEOUT).returncode
            except subprocess.TimeoutExpired:
                continue
            finally:
                shutil.rmtree(own, ignore_errors=True)  # a command left running can still be writing there
            out.seek(0)
            err.seek(0)
            answer, errors = out.read(), err.read()
            break
    else:
        sys.exit(f"no answer in {TRIES} tries of {TIMEOUT} seconds")
    try:
        result = json.loads(answer)
    except json.JSONDecodeError:
        sys.exit(f"exit {code}: {(errors or answer).strip()[-400:]}")
    if result.get("is_error") or not result.get("structured_output"):
        sys.exit(f"{result.get('subtype')}: {str(result.get('result'))[:400]}")
    print(json.dumps({**result["structured_output"], "cost": result.get("total_cost_usd")}))


if __name__ == "__main__":
    main()
