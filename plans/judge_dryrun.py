"""Dry run: judge every active work item without writing work.json. Writes plans/judge-dryrun.json."""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
import server

limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
items = [i for i in server.load_work()["items"].values() if i["state"] == "active"]
items = items[:limit] if limit else items

def one(i):
    try:
        got = server.judge_item(i)
        return {"id": i["id"], "title": i["title"], **(got[0] | {"cost": got[2]} if got else {"state": "no-reply"})}
    except Exception as e:
        return {"id": i["id"], "title": i["title"], "state": "error", "error": repr(e)[:200]}

with ThreadPoolExecutor(6) as pool:
    rows = list(pool.map(one, items))
out = server.HERE / "plans" / "judge-dryrun.json"
out.write_text(json.dumps(rows, indent=1))
from collections import Counter
print(Counter(r["state"] for r in rows), "cost $%.3f" % sum(r.get("cost", 0) for r in rows))
