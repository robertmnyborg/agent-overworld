"""python3 evals/test_merge.py: a note joins the tab that owns its goal, can be undone, and finished tabs that ask nothing leave the list."""
import json, sys, tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

A, B, C = ("term_" + c * 32 for c in "abc")


def tab(i, title, **kw):
    return {"id": i, "title": title, "workspace": "ws_1", "ws_title": "Content", "agent": "claude", "status": "waiting", "transcript": f"/x/{title}.jsonl",
            "cwd": "/x", "action": None, "ask": "Which three?", "recap": "", "full": title, "turn_role": "assistant", "subagents": [], **kw}


tabs = [tab(A, "New note"), tab(B, "Pillars", action={"kind": "decision", "action": "Approve the pillars?"}), tab(C, "Gone", status="done")]
calls, blocked = [], []
server.agent_sessions = lambda: {A: {"pid": 1}, B: {"pid": 1}, C: {"pid": 2}}
server.alive = lambda pid: pid == 1  # C's agent has exited, which its "done" status does not show
server.THREADS = Path(tempfile.mkdtemp()) / "threads.json"
server.THREADS.write_text(json.dumps({"slack:C1:1.2": A}))
server._where = lambda surface: ({"id": "ws_1"},)
server.state = lambda: {"regions": [{"title": "Content", "sessions": tabs}]}
server.cmux2 = SimpleNamespace(CLI="cmux", snapshot=lambda: {"agents": blocked})
server.subprocess = SimpleNamespace(**{**vars(server.subprocess), "run": lambda a, **k: calls.append((a, k.get("input"))) or SimpleNamespace(returncode=0, stderr="", stdout="")})
server.CAPTURE_LOG = Path(tempfile.mkdtemp()) / "captures.jsonl"
server.CAPTURE_LOG.write_text(json.dumps({"id": "w1", "at": server.time.time(), "text": "From my phone: pillars?", "routed": "new", "surface": A, "workspace": "ws_0", "key": "slack:C1:1.2"}) + "\n"
                              + json.dumps({"id": "w2", "at": server.time.time(), "text": "Second note, same thread", "routed": "continued", "surface": A, "workspace": "ws_0", "key": "slack:C1:1.2"}) + "\n")


def refused(*args):
    try:
        server.merge_capture(*args, "g", "f")
    except ValueError:
        return not calls
    return False


def work(i, *sessions, **kw):
    return {"id": i, "title": i, "people": [], "sources": [], "state": "active", "sessions": list(sessions), **kw}


box = [{"seeded": True, "skip": [], "items": {"note": work("note", "/x/New note.jsonl", sources=["slack:C1:1.2"], asked_by=[{"person": "Dana", "ask": "x"}]),
                                              "goal": work("goal", "/x/Pillars.jsonl", state="done", auto_done=True)}}]
first = json.loads(json.dumps(box[0]))
server.load_work = lambda: json.loads(json.dumps(box[0]))
server.save_work = lambda w: box.__setitem__(0, w)

listed = server.goal_tabs(A)
assert listed == f"{B} | Content | Pillars | Approve the pillars?", listed
assert refused(A, A) and refused(A, C) and refused(A, "term_" + "d" * 32)
blocked.append({"terminal_id": B, "state": "blocked"})
assert refused(A, B), "a message would answer the menu"
blocked.clear()

row = server.merge_capture(A, B, "Pick the pillars", "The reel's four tests")
sent = calls.pop()
assert B in sent[0] and "From my phone: pillars?" in sent[1] and "Second note, same thread" in sent[1] and "The reel's four tests" in sent[1] and row["id"] in sent[1]
assert [r["id"] for r in server.recent_captures()] == [row["id"]], "the merge replaces the note's first row"

assert "never Robert's approval" in sent[1]
assert list(box[0]["items"]) == ["goal"], "no item is left that would reopen the closed tab"
assert box[0]["items"]["goal"]["people"] == ["Dana"] and box[0]["items"]["goal"]["sources"] == ["slack:C1:1.2"]
assert box[0]["skip"] == ["/x/New note.jsonl"]
assert box[0]["items"]["goal"]["state"] == "active" and "auto_done" not in box[0]["items"]["goal"], "the merged work stays on the board"
assert json.loads(server.THREADS.read_text()) == {"slack:C1:1.2": B}
assert refused(A, B), "the same tab cannot hand its note over twice"
assert refused(B, A), "two tabs that pick each other must not both close"
tabs.append(tab("term_" + "e" * 32, "Later note"))
assert refused("term_" + "e" * 32, A), "A is closing"

# a note that lands in the closing tab goes on to the owner, once
with open(server.CAPTURE_LOG, "a") as f:
    f.write(json.dumps({"id": "late", "at": server.time.time(), "text": "Late note", "routed": "continued", "surface": A, "workspace": "ws_0", "key": None}) + "\n")
server.forward_late(row)
server.forward_late(row)
assert len(calls) == 1 and B in calls[0][0] and "Late note" in calls.pop()[1]
# a merge deletes the item a second note was just matched to: the note is matched again, not lost
real = server.route_capture, server.deliver_to_item, server.cmux
picks, sent_to = [{"id": "gone", "title": "gone"}, {"id": "goal", "title": "goal"}], []


def deliver(item, text, key):
    if item["id"] not in server.load_work()["items"]:
        raise KeyError(item["id"])
    sent_to.append(item["id"])
    return {"routed": "continued", "message": "", "surface": B, "workspace": "ws_1"}


server.route_capture, server.deliver_to_item = (lambda text, key: (picks.pop(0), "match")), deliver
server.cmux = lambda *a: json.dumps({"windows": []})
assert server.capture("plain second note")["item"] == "goal" and sent_to == ["goal"] and not picks
server.route_capture, server.deliver_to_item, server.cmux = real

fresh = []
server.capture = lambda text, route: fresh.append((text, route)) or {"routed": "new", "message": "", "surface": C, "workspace": "ws_0", "key": None}
for n, stop in (("menu", lambda: blocked.append({"terminal_id": B, "state": "blocked"})), ("exited", lambda: setattr(server, "alive", lambda pid: False))):
    with open(server.CAPTURE_LOG, "a") as f:
        f.write(json.dumps({"id": n, "at": server.time.time(), "text": n, "routed": "continued", "surface": A, "workspace": "ws_0", "key": None}) + "\n")
    stop()
    server.forward_late(row)
    blocked.clear()
assert not calls and fresh == [("menu", False), ("exited", False)], "never pasted into a menu or a shell"
server.alive = lambda pid: pid == 1

opened = []
server.cmux = lambda *a: json.dumps({"windows": [{"workspaces": [{"id": "ws_9", "title": server.SCRATCH}]}]})
def checked(*a):
    opened.append(a)
    if a[0] == "rename-tab":
        raise RuntimeError("cmux timed out")  # a failed rename must not stop the undo
    return f"OK {C}"


server.checked_cmux = checked
blocked.append({"terminal_id": B, "state": "blocked"})
try:
    server.redirect_capture(row["id"], "new")
    raise SystemExit("undo must not type into a menu")
except RuntimeError:
    assert not calls and not opened
blocked.clear()
back = server.redirect_capture(row["id"], "new")
assert "Ignore the capture" in calls.pop()[1] and back["surface"] == C and back["workspace"] == "ws_9"
assert any("--resume 'New note'" in x for x in opened[0]), opened[0]

assert json.loads(server.THREADS.read_text()) == {"slack:C1:1.2": C} and box[0]["skip"] == []
goal, note = box[0]["items"]["goal"], box[0]["items"]["note"]
assert goal["people"] == [] and goal["asked_by"] == [] and goal["sources"] == []
assert {**note, "updated": 0, "meta": {}} == {**first["items"]["note"], "updated": 0, "meta": {}}, "undo restores the note's own item"

# a note's item that other sessions share keeps its own senders and loses only this tab's
mine, other = {"person": "Ann", "ask": "x", "surface": A}, {"person": "Bo", "ask": "y", "surface": B}
box[0] = {"seeded": True, "skip": [], "items": {"shared": work("shared", "/x/New note.jsonl", "/x/other.jsonl", asked_by=[mine, other]), "goal": work("goal", "/x/Pillars.jsonl")}}
before = json.loads(json.dumps(box[0]["items"]["shared"]))
got = server.merge_work(tabs[0], tabs[1], [])
assert got["gained"] == {"senders": [mine], "people": ["Ann"], "sources": []}
assert box[0]["items"]["shared"]["asked_by"] == [other] and box[0]["items"]["goal"]["asked_by"] == [mine]
server.unmerge_work({"transcript": "/x/New note.jsonl", "owner": "/x/Pillars.jsonl", **got}, C, B)
back = box[0]["items"]["shared"]
assert sorted(back["sessions"]) == sorted(before["sessions"]) and mine in back["asked_by"] and other in back["asked_by"]
assert box[0]["items"]["goal"]["asked_by"] == [] and box[0]["skip"] == []

# neither tab filed yet: both senders wait, and undo splits them again. {..: dict} is how one sender was stored before.
box[0] = {"seeded": True, "skip": [], "items": {}, "pending_senders": {A: mine, B: [other]}}
got = server.merge_work(tabs[0], tabs[1], ["slack:C1:1.2"])
assert box[0]["pending_senders"] == {B: [other, mine]}
server.unmerge_work({"transcript": "/x/New note.jsonl", "owner": "/x/Pillars.jsonl", **got}, C, B)
assert box[0]["pending_senders"] == {B: [other], C: [mine]}

# two notes on one item both merge; undoing the first must not bring back the second
late = tab("term_" + "f" * 32, "other", transcript="/x/other.jsonl")
theirs = {"person": "Bo", "ask": "y", "surface": late["id"]}
box[0] = {"seeded": True, "skip": [], "items": {"shared": work("shared", "/x/New note.jsonl", "/x/other.jsonl", asked_by=[mine, theirs], sources=["k1", "k2"]), "goal": work("goal", "/x/Pillars.jsonl")}}
one, two = server.merge_work(tabs[0], tabs[1], ["k1"]), server.merge_work(late, tabs[1], ["k2"])
assert list(box[0]["items"]) == ["goal"]
server.unmerge_work({"transcript": "/x/New note.jsonl", "owner": "/x/Pillars.jsonl", **one}, C, B)
back = box[0]["items"]["shared"]
assert (back["sessions"], back["asked_by"], back["sources"]) == (["/x/New note.jsonl"], [mine], ["k1"]) and box[0]["skip"] == ["/x/other.jsonl"]
server.unmerge_work({"transcript": "/x/other.jsonl", "owner": "/x/Pillars.jsonl", **two}, C, B)
back = box[0]["items"]["shared"]
assert sorted(back["sessions"]) == ["/x/New note.jsonl", "/x/other.jsonl"] and back["sources"] == ["k1", "k2"] and box[0]["items"]["goal"]["sources"] == []

# the note's item was marked done after the merge; and two notes from one person leave no name behind
again = {"person": "Ann", "ask": "z", "surface": late["id"]}
box[0] = {"seeded": True, "skip": [], "items": {"one": work("one", "/x/New note.jsonl", "/x/more.jsonl", asked_by=[mine]), "two": work("two", "/x/other.jsonl", asked_by=[again]),
                                                "goal": work("goal", "/x/Pillars.jsonl", people=["Zoe"])}}
one, two = server.merge_work(tabs[0], tabs[1], []), server.merge_work(late, tabs[1], [])
box[0]["items"]["one"].update(state="done", auto_done=True)
server.unmerge_work({"transcript": "/x/New note.jsonl", "owner": "/x/Pillars.jsonl", **one}, C, B)
assert box[0]["items"]["one"]["state"] == "active" and "auto_done" not in box[0]["items"]["one"]
assert box[0]["items"]["goal"]["people"] == ["Zoe", "Ann"], "the second note still has her"
server.unmerge_work({"transcript": "/x/other.jsonl", "owner": "/x/Pillars.jsonl", **two}, C, B)
assert box[0]["items"]["goal"]["people"] == ["Zoe"]

# an owner with no item yet keeps the threads saved only on the note's item
box[0] = {"seeded": True, "skip": [], "items": {"note": work("note", "/x/New note.jsonl", sources=["k9"])}}
assert server.merge_work(tabs[0], tabs[1], [])["threads"] == ["k9"]

# the owner gets filed between merge and undo
box[0] = {"seeded": True, "skip": [], "items": {}, "pending_senders": {A: [mine]}}
got = server.merge_work(tabs[0], tabs[1], ["k1", "k2"])
box[0]["items"]["goal"] = work("goal", "/x/Pillars.jsonl", sources=["k0", "k1", "k2"])
for s in server.take_pending(box[0], B):
    server.add_sender(box[0]["items"]["goal"], s)
server.unmerge_work({"transcript": "/x/New note.jsonl", "owner": "/x/Pillars.jsonl", **got}, C, B)
assert box[0]["items"]["goal"]["people"] == [] and box[0]["pending_senders"] == {C: [mine]}
assert box[0]["items"]["goal"]["sources"] == ["k0"], "every moved thread leaves the owner"

# a merged note only goes back to its own tab
try:
    server.redirect_capture(row["id"], "goal")
    raise SystemExit("moving a merged note to another item should be refused")
except RuntimeError:
    assert not calls

E = "term_" + "e" * 32
server.agent_sessions = lambda: {E: {"pid": 1}}
assert server.merge_capture(B, E, "g", "f")["surface"] == E, "an undone merge no longer holds the tab"
assert box[0]["avoid"] == {C: "goal"}, "the sorter must not file the note back"
calls.clear()
was_open = len(opened)
try:
    server.redirect_capture(row["id"], "new")
    raise SystemExit("the same undo ran twice")
except RuntimeError:
    assert len(opened) == was_open and not calls
server.CAPTURE_LOG.write_text("\n".join(l for l in server.CAPTURE_LOG.read_text().splitlines() if json.loads(l).get("redirected_from") != row["id"]) + "\n")  # as if not undone
server.alive = lambda pid: False
assert server.redirect_capture(row["id"], "new")["surface"] == C and not calls, "undo works, and types nothing, after the owner's Claude exited"
server.alive = lambda pid: pid == 1

# moving the owner's own note leaves the tab open while a merged note lives in it, and closes it otherwise
E2 = tab(E, "Later note")
tabs[:] = [E2]
server.deliver_to_item = lambda item, text, key: {"routed": "resumed", "message": "", "surface": C, "workspace": "ws_1"}
box[0]["items"]["third"] = work("third")
for n, merged in (("o1", True), ("o2", False)):
    rows = [{"id": n, "at": server.time.time(), "text": "own note", "routed": "new", "surface": E, "workspace": "ws_1", "key": None, "pr": "u/1", "job": "job"}]
    box[0]["items"]["job"] = work("job", "/x/Later note.jsonl", prs={"u/1": "t"})
    if merged:
        rows.append({"id": "m1", "at": server.time.time(), "text": "merged", "routed": "continued", "surface": E, "workspace": "ws_1", "merged_from": {"surface": B}})
    server.CAPTURE_LOG.write_text("".join(json.dumps(r) + "\n" for r in rows))
    calls.clear()
    opened.clear()
    server.redirect_capture(n, "third")
    assert ("job" in box[0]["items"]) == merged and not box[0]["items"].get("job", {}).get("prs"), "the PR leaves; the item stays only for the merged note"
    assert bool(calls) == merged and any("close-surface" in o for o in opened) != merged, (n, calls, opened)

server.cached_action = lambda full: {"kind": "none" if full == "quiet" else "decision"}
notes, cleared = [], []


def run(a, **k):
    if "list" in a:
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps(notes))
    cleared.append(a[-1])
    return SimpleNamespace(returncode=0, stderr="", stdout="")


server.subprocess.run = run
quiet = tab(A, "quiet")
for t, title, clears in ((quiet, "Claude finished", True), (quiet, "claude-code is done", True), (quiet, "Claude reported an error", False),
                         (tab(A, "asks"), "Claude finished", False), ({**quiet, "turn_role": "user"}, "Claude finished", False),
                         ({**quiet, "subagents": [{"status": "running"}]}, "Claude finished", False)):
    tabs[:], notes[:] = [t], [{"id": "n1", "terminal_id": A, "unread": True, "title": title}, {"id": "n2", "terminal_id": B, "unread": True, "title": title}]
    cleared.clear()
    server.clear_finished()
    assert cleared == (["n1"] if clears else []), (t["title"], title, cleared)
print("ok")
