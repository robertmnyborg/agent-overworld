"""python3 evals/test_send_guard.py: a reply is refused when the session has replied again since the question was read, and only then."""
import json, os, sys, threading, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

pasted = []
LONG = "Older text. " * 60 + "Ship it? \U0001F680 yes or no"
server.agent_sessions = lambda: {"term_a": {"full": LONG, "pid": os.getpid()}, "term_c": {"full": "All done. Proceed?", "pid": os.getpid()}, "term_b": {"full": "", "pid": os.getpid()}}
server.alive = lambda pid: True
server.subprocess = SimpleNamespace(**{**vars(server.subprocess), "run": lambda *a, **k: pasted.append(k["input"]) or SimpleNamespace(returncode=0, stderr="")})
httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()


def send(surface, **extra):
    body = json.dumps({"workspace": "ws", "surface": surface, "text": "yes", **extra}).encode()
    try:
        return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{httpd.server_port}/api/send", body)).status
    except urllib.error.HTTPError as e:
        return e.code


assert send("term_a", ask=LONG[-399:]) == 200  # 400 UTF-16 units: the rocket takes two
assert send("term_a", ask="Which colour?") == 409, "it replied again"
assert send("term_a") == 200, "pages that send no question still work"
assert send("term_b", ask="read off the screen") == 200, "no transcript to compare with"
assert send("term_c", ask="Proceed?") == 409, "a new reply that ends the same way"
assert send("term_c", ask="All done. Proceed?") == 200
assert pasted == ["yes"] * 4, pasted
print("ok")
