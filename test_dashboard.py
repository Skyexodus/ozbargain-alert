"""Run: python test_dashboard.py  (offline; uses a temp folder, never your real list)"""
import http.client
import tempfile
import threading
from pathlib import Path

import ozb_alert as o

tmp = Path(tempfile.mkdtemp())
o.HERE, o.WATCHLIST, o.HISTORY, o.STATUS = tmp, tmp / "watchlist.json", tmp / "history.json", tmp / "STATUS.md"
o.backfill = lambda history, watch: 0

w = o.clean_watch({"name": " Whisky ", "match": ["tag/Whisky", " "], "max_price": 80})
assert w == {"name": "Whisky", "type": "group", "match": ["tag/whisky"], "exclude": [], "max_price": 80}
assert o.clean_watch({"name": "SSD"})["match"] == ["ssd"]


def fails(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    return False


for bad in ({"name": ""}, {"name": "a", "max_price": -1}, {"name": "a", "max_price": float("nan")},
            {"name": "a", "match": ["a+"]}, {"name": "a", "match": "a"}):
    assert fails(o.clean_watch, bad), bad

o.save_watch(w)
o.save_watch(o.clean_watch({"name": "SSD"}))
assert fails(o.save_watch, o.clean_watch({"name": "ssd"}))  # duplicate
assert fails(o.save_watch, w, "Gone")

# Renaming keeps position and past deals when the lookup finds nothing
o.save_json(o.HISTORY, {"Whisky": {"deals": [{"title": "x"}]}})
o.save_watch(o.clean_watch({"name": "Scotch"}), "Whisky")
assert [i["name"] for i in o.load_watchlist()["items"]] == ["Scotch", "SSD"]
assert o.load_json(o.HISTORY, {}) == {"Scotch": {"deals": [{"title": "x"}]}}

o.remove_watch("Scotch")
assert [i["name"] for i in o.load_watchlist()["items"]] == ["SSD"]
assert o.load_json(o.HISTORY, {}) == {}

# Only this PC's own address and Tailscale names are let in
server = o.DashboardServer(("127.0.0.1", 0), o.DashboardHandler)
threading.Thread(target=server.serve_forever, daemon=True).start()
port = server.server_port
for host, status in ((f"localhost:{port}", 200), ("tower.tail1234.ts.net:8443", 200), ("evil.com", 403),
                     (f"192.168.1.5:{port}", 403), ("x.ts.net.evil.com", 403), ("x.ts.net:8443@evil.com", 403)):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", "/api/data", headers={"Host": host})
    assert c.getresponse().status == status, host
print("ok")
