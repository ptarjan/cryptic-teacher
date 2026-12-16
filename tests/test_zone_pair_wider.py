#!/usr/bin/env python3
# Canberra Times solution grids: a puzzle paired with an article that lists no full-scale image is looked for in that article's
# square zones (solution_zones), and one paired two or more days on also in the articles printed the day after it; a puzzle on the
# wrong-pair list is looked for in its pair article alone; a failed read is due once where those hold images now (zone_pair_widened).
#
#     python3 tests/test_zone_pair_wider.py
#
# No image is read: the zones are put in by hand, the cache is a folder of this run's own.
import datetime
import json
import os
import tempfile
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ["HOME"] = str(tmp / "home")

import _path  # puts tools/ on sys.path
import trove_solution_ocr as t
import file_trove_puzzles as ftp

D = datetime.date
CACHE = tmp / "trove"
SOL = tmp / "trove-solutions"
CACHE.mkdir()
SOL.mkdir()
ftp.CACHE = CACHE
G = ["..#", "...", "#.."]

day = D(1983, 3, 3)
puzzle = CACHE / "p"
nxt = CACHE / "n1"      # printed the day after
pair = CACHE / "n2"     # the pair article, two days after
quick = CACHE / "q"     # a solution article: never a host
articles = [(day, puzzle, False), (D(1983, 3, 4), nxt, False), (D(1983, 3, 5), pair, False), (D(1983, 3, 4), quick, True)]

# pair_hosts: the pair article; at a lag of two or more also the day after's articles, never the puzzle's own or a Solution article
assert t.pair_hosts("n2", puzzle, day, articles) == {"n2", "n1"}
assert t.pair_hosts("n1", puzzle, day, articles) == {"n1"}  # a lag of one: the pair alone, as before
# a puzzle on the wrong-pair list is looked for in its pair article alone
wrong = sorted(t.wrong_pairs())[0]
assert wrong.startswith("canberra-") and t.pair_hosts("n2", puzzle, day, articles, wrong) == {"n2"}
assert t.pair_hosts("n2", puzzle, day, articles, "canberra-830303") == {"n2", "n1"} or "canberra-830303" in t.wrong_pairs()

# pair_zones: the listed images when there are any, else the article's square zones
where = SOL / "n1"
where.mkdir()
(where / "zone2_full.png").write_bytes(b"x")
(where / "solution_full.json").write_text(json.dumps({"fetched": "2026-12-10T10:00:00+00:00", "images": ["zone2_full.png"]}))
zones = {"n2": ([(CACHE / "n2-zone3.png", ("solution",))], 0), "n1": ([(CACHE / "n1-zone9.png", ("solution",))], 0)}
t.solution_zones = lambda d, cache=CACHE: zones[d.name]
got, lacking = t.pair_zones(nxt, CACHE)
assert [p.name for p, _ in got] == ["zone2_full.png"] and all(h == () for _, h in got) and lacking == 0
assert t.pair_zones(pair, CACHE) == zones["n2"]
assert t.pair_zones(pair, CACHE, wrong) == ([], 0)  # a wrong pair: the listed images alone

# pair_widened: images the read before did not look at (the pair's own zones, the day after's listed images), else not
(SOL / "pairs.tsv").write_text("canberra-830303\tn2\t1983-03-05\tlag2\ncanberra-830304\tn1\t1983-03-04\tlag1\n")
t._PAIRS.clear()
assert t.pair_widened("canberra-830303", day, CACHE, articles)
assert not t.pair_widened("canberra-830399", day, CACHE, articles)  # no pair
zones["n2"] = ([], 0)
zones["n1"] = ([], 0)
assert t.pair_widened("canberra-830303", day, CACHE, articles)  # n1's listed image, the day after
(where / "solution_full.json").unlink()
assert not t.pair_widened("canberra-830303", day, CACHE, articles)
assert not t.pair_widened("canberra-830304", day, CACHE, articles)  # a lag of one holds no zones: nothing new

# due_reason: a failed read without the ZONE_WIDER mark is due where pair_widened says so, once
row = {"id": "canberra-830303", "article": "p", "inputs": "h", "zone": "no solution zone in the cache for it", "zoneAt": "2026-12-11T00:00:00+00:00",
       "zoneReader": t.ZONE_READER}
t._DAY_OF.clear()
t._articles = lambda cache: articles
zones["n2"] = ([(CACHE / "n2-zone3.png", ())], 0)
assert ftp.zone_pair_widened(row)
assert ftp.due_reason(row, "h", None, short=True) == ftp.SOLUTION_ZONE_READ
assert not ftp.zone_pair_widened({**row, ftp.ZONE_WIDER: True})
assert ftp.due_reason({**row, ftp.ZONE_WIDER: True}, "h", None, short=True) is None
assert ftp.zone_marks({"zoneHost": "n2"})[ftp.ZONE_WIDER] is True
# a wrong-pair puzzle finds no zone anywhere, whatever its article holds
assert t.find_solution_zone(puzzle, G, day, CACHE, articles, wrong)[0] is None
assert t.find_solution_zone(puzzle, G, day, CACHE, articles, wrong)[1].endswith("canberra_wrong_pair.json)")
print("ok")
