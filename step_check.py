#!/usr/bin/env python3
"""Independent check of one finished step: a fresh Claude session that did not do the work and cannot change it.

  step_check.py <folder> < task.md     prints {"problems": [...], "unchecked": [...], "cost": n}; exits 1 if it could not check

steps.py runs this before it lets a step count as done. macOS blocks the checker from writing in the step's folder or anywhere under the home folder,
reading saved keys, reaching apps on this Mac, and running the tools that push, post, deploy or open tabs.
"""
import json, os, subprocess, sys, tempfile

HOME = os.path.expanduser("~")
CLAUDE = f"{HOME}/.local/bin/claude"
TIMEOUT, TRIES = 240, 2  # checks took 49 to 136 s, but 1 in 10 hung (2027-01-01); both tries fit in the step's 10-minute Bash call
CAP = "3"  # dollars
NO_EXEC = ("cmux", "osascript", "open", "launchctl", "docker", "secret", "dbrun", "psql", "gh", "gh-axi", "agy", "ssh")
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


def profile(folder):
    return f"""(version 1)
(allow default)
(deny file-write* (subpath "{HOME}") (subpath "{folder}"))
(allow file-write* (subpath "{HOME}/.claude") (regex #"^{HOME}/\\.claude\\.json"))
(deny file-write* (subpath "{HOME}/.claude/skills") (subpath "{HOME}/.claude/hooks") (subpath "{HOME}/.claude/plugins")
  (subpath "{HOME}/.claude/agents") (subpath "{HOME}/.claude/projects") (regex #"^{HOME}/\\.claude/[^/]+\\.(md|json)$"))
(deny file-read* (regex #"^{HOME}/\\.env") (subpath "{HOME}/.ssh") (subpath "{HOME}/.aws") (subpath "{HOME}/.config"))
(deny process-exec (regex #"/({"|".join(NO_EXEC)})$"))
(deny network-outbound (remote ip "localhost:*"))
"""


def main():
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "LANG", "TMPDIR", "CLAUDE_CODE_OAUTH_TOKEN") if k in os.environ}
    env["PATH"] = f"{HOME}/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",  # no login: nothing can be pushed
               BASH_DEFAULT_TIMEOUT_MS="60000", BASH_MAX_TIMEOUT_MS="60000")
    task = RULES + sys.stdin.read()
    for _ in range(TRIES):
        # Files, not pipes: a command the checker left running would hold a pipe open past the timeout.
        with tempfile.NamedTemporaryFile("w", suffix=".sb") as sb, tempfile.TemporaryFile("w+") as out, tempfile.TemporaryFile("w+") as err:
            sb.write(profile(os.path.realpath(sys.argv[1])))
            sb.flush()
            cmd = ["sandbox-exec", "-f", sb.name, CLAUDE, "-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
                   "--model", "opus", "--effort", "medium", "--tools", "Bash,Read,Grep,Glob", "--permission-mode", "bypassPermissions",
                   "--settings", json.dumps({"sandbox": {"enabled": False}}),  # a second sandbox cannot start inside this one
                   "--max-budget-usd", CAP, "--output-format", "json", "--json-schema", json.dumps(SCHEMA)]
            try:
                code = subprocess.run(cmd, cwd=sys.argv[1], env=env, input=task, stdout=out, stderr=err, text=True, timeout=TIMEOUT).returncode
            except subprocess.TimeoutExpired:
                continue
            out.seek(0)
            err.seek(0)
            answer, errors = out.read(), err.read()
            break
    else:
        sys.exit(f"no answer in {TRIES} tries of {TIMEOUT // 60} minutes")
    try:
        result = json.loads(answer)
    except json.JSONDecodeError:
        sys.exit(f"exit {code}: {(errors or answer).strip()[-400:]}")
    if result.get("is_error") or not result.get("structured_output"):
        sys.exit(f"{result.get('subtype')}: {str(result.get('result'))[:400]}")
    print(json.dumps({**result["structured_output"], "cost": result.get("total_cost_usd")}))


if __name__ == "__main__":
    main()
