#!/usr/bin/env python3
# A cryptic's "Yesterday's cryptic" solution sits beside the Quick's in the Quick article's own zones (Canberra Times,
# 1 Aug 1991, Quick 745: zone3 is "Yesterday's quick", zone4 "Yesterday's cryptic", real crops). The pairing takes a
# thumbnail only when its blocks are the puzzle's own, and never the Quick's.
#
#     python3 tests/test_trove_quick_thumbs.py
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fetch_trove as ft

FIX = ROOT / "tests" / "fixtures" / "trove_quick_thumbs"
grid = json.loads((FIX / "grid.json").read_text())["grid"]
quick, cryptic = str(FIX / "zone3_full.png"), str(FIX / "zone4_full.png")
fails = 0


def check(what, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + what)
    fails += not ok


check("both thumbnails listed: the one with the puzzle's blocks is taken", ft.thumbnail_for([quick, cryptic], grid) == cryptic)
check("the order of the list does not matter (no position rule)", ft.thumbnail_for([cryptic, quick], grid) == cryptic)
check("only the Quick's thumbnail there: refused, whatever its place", ft.thumbnail_for([quick], grid) is None)
check("the same grid as the Quick's own rival: refused", ft.thumbnail_for([cryptic], grid, [grid]) is None)

# End to end offline: the Quick of the next day is looked at, and a pair is written only for a matching thumbnail.
tmp = Path(tempfile.mkdtemp())
out, sol = tmp / "trove", tmp / "sol"
(out / "index").mkdir(parents=True)
sol.mkdir()
(out / "index" / "1991.jsonl").write_text(json.dumps(
    {"id": "122374766", "date": "Thursday 1 August 1991", "page": "18", "title": "Quick 745", "snippet": ""}) + "\n")
ft.puzzle_grid_of = lambda pid: grid
day = datetime.date(1991, 7, 31)
check("the Quick of the next day is the candidate", ft.quick_candidates(str(out), day) == [("122374766", datetime.date(1991, 8, 1))])
check("no Quick two days on while the next day printed one", ft.quick_candidates(str(out), day, (2,)) == [])
ft.pair_candidates = lambda *a, **k: []
ft.fetch_thumbnails = lambda tv, o, z, aid, tall=False: [cryptic, quick]
said = ft.solve_by_thumbnail(None, str(out), str(sol), "canberra-910731", day)
rows = (sol / ft.PAIRS).read_text().splitlines()
check("a matching thumbnail is paired at lag 1", rows == ["canberra-910731\t122374766\t1991-07-31\tlag1"] and "no solution" not in said)
ft.fetch_thumbnails = lambda tv, o, z, aid, tall=False: [quick]
said = ft.solve_by_thumbnail(None, str(out), str(sol), "canberra-910731", day)
check("only the Quick's thumbnail: no pair, a cause given",
      len((sol / ft.PAIRS).read_text().splitlines()) == 1 and "no solution thumbnail matches its blocks" in said)
if fails:
    sys.exit(1)
