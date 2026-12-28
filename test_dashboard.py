"""Run: python test_dashboard.py  (offline; uses a temp folder, never your real list)"""
import tempfile
from pathlib import Path

import ozb_alert as o

tmp = Path(tempfile.mkdtemp())
o.HERE, o.WATCHLIST, o.HISTORY = tmp, tmp / "watchlist.json", tmp / "history.json"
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
print("ok")
