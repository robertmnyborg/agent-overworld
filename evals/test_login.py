"""python3 evals/test_login.py: the login warning shows from 7 days before the end, after the end, and when signed out, and not before."""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

END = "2027-01-06T12:04:17.538Z"
end = datetime.fromisoformat(END.replace("Z", "+00:00")).timestamp()
say = lambda left, **k: server.login_warning({"loggedIn": True, "loginExpiresAt": END, **k}, end - left)
DAY = 86400
assert server.login_warning({}, end) is None, "not checked yet"
assert say(7 * DAY + 1) is None
assert "in 7 days." in say(7 * DAY)
assert "in 1 day." in say(DAY + 60)
assert "in 5 hours." in say(5 * 3600 + 60)
assert "in 1 hour." in say(60)
assert "ended" in say(-60) and "claude auth login" in say(-60)
assert say(-60, loginExpiresAt="2027-07-06T12:04:17.538Z") is None, "renewed"
assert "signed out" in server.login_warning({"loggedIn": False}, end)
print("ok")
