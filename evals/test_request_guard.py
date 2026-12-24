#!/usr/bin/env python3
"""Checks that requests caused by other websites are refused before any route runs. cmux is stubbed: no live state.

Usage: python3 evals/test_request_guard.py   (exit 0 when all pass)
"""
import http.client, os, sys, tempfile, threading
from http.server import ThreadingHTTPServer
from pathlib import Path

os.environ["HOME"] = tempfile.mkdtemp()
os.environ.pop("OVERWORLD_HOST", None)
os.environ["OVERWORLD_ALLOWED_HOSTS"] = "mac.example.ts.net"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

calls = []
server.cmux = lambda *a, **k: calls.append(a) or ""
server.capture_logged = lambda text, route=True: calls.append(("capture", text)) or {"ok": True}
httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
PORT = httpd.server_port
HERE = f"127.0.0.1:{PORT}"


def check(name, want, method, path, host=HERE, origin=None, body=None, runs=0):
    calls.clear()
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
    c.request(method, path, body, {"Host": host, **({"Origin": origin} if origin else {})})
    got = c.getresponse().status
    c.close()
    assert (got, len(calls)) == (want, runs), f"{name}: status {got} (want {want}), cmux calls {calls}"
    print("ok  ", name)


NEW, CAP = ("POST", "/api/new-workspace"), ("POST", "/api/capture")
check("other site's post", 403, *NEW, origin="https://evil.example", body="{}")
check("other site's capture", 403, *CAP, origin="https://evil.example", body='{"text":"x"}')
check("opaque origin", 403, *NEW, origin="null", body="{}")
check("another local port", 403, *NEW, origin="http://127.0.0.1:1", body="{}")
check("lookalike origin", 403, *NEW, origin=f"http://{HERE}.evil.example", body="{}")
check("rebound host, read", 403, "GET", "/m", host=f"evil.example:{PORT}")
check("rebound host, post", 403, *NEW, host=f"evil.example:{PORT}", origin=f"http://evil.example:{PORT}", body="{}")
check("desktop page", 200, "GET", "/")
check("phone page by localhost", 200, "GET", "/m", host=f"localhost:{PORT}")
check("own page's post", 200, *NEW, origin=f"http://{HERE}", body="{}", runs=1)
check("Hammerspoon capture (no Origin)", 200, *CAP, body='{"text":"x"}', runs=1)
check("allowed extra name over https", 200, *NEW, host="mac.example.ts.net", origin="https://mac.example.ts.net", body="{}", runs=1)
print("all passed")
