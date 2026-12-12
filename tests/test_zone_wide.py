#!/usr/bin/env python3
# Canberra Times solution grids: pairs.tsv rows of every lag are pairs, and a puzzle the paired article gives no
# sure match for is looked for in every full-scale image within WIDE_WINDOW days, accepted only on a sure block match that no
# other puzzle in the window shares or rivals; a failed puzzle is due once under the new reader and again when an image arrives.
#
#     python3 tests/test_zone_wide.py
#
# No image is read: the block fits are put in by hand, the cache is a folder of this run's own.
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
H = ["#..", "...", "..#"]
K = ["...", ".#.", "..."]

# pair_lag: the fourth field, 1 when absent, None for a field that is no lag.
assert t.pair_lag(["a", "1"]) == 1
assert t.pair_lag(["a", "1", "1983-03-04"]) == 1
assert t.pair_lag(["a", "1", "1983-03-04", "lag1"]) == 1
assert t.pair_lag(["a", "1", "1983-03-04", "lag7"]) == 7
assert t.pair_lag(["a", "1", "1983-03-04", "x"]) is None

# solution_pairs keeps a row of any lag (a lag of one written with or without the field), the nearest article of a puzzle.
(SOL / "pairs.tsv").write_text(
    "canberra-690108\t107\t1969-01-08\n"
    "canberra-830304\t116\t1983-03-04\tlag1\n"
    "canberra-830305\t117\t1983-03-05\tlag2\n"
    "canberra-830306\t118\t1983-03-06\tlag9\n"
    "canberra-830307\t119\t1983-03-07\tlag1\n"
    "canberra-830307\t120\t1983-03-07\tlag3\n")
t._PAIRS.clear()
assert t.solution_pairs(CACHE) == {"canberra-690108": "107", "canberra-830304": "116", "canberra-830305": "117",
                                   "canberra-830306": "118", "canberra-830307": "119"}, t.solution_pairs(CACHE)


def article(name, day, grid=None, sol=False):
    d = CACHE / name
    if grid is not None:
        t._ZONE_RIVALS[d / "grid.jpg"] = grid
    return (day, d, sol)


def host(name, images, fetched="2026-12-10T10:00:00+00:00"):
    """A host's folder in trove-solutions, its listed images real files."""
    where = SOL / name
    where.mkdir(exist_ok=True)
    for i in images:
        (where / i).write_bytes(b"x")
    (where / "solution_full.json").write_text(json.dumps({"fetched": fetched, "images": images}))


def forget():
    t._WIDE_NAMES.clear()
    t._WIDE_IMAGES.clear()
    t._WIDE_DAYS.clear()
    t._DAY_OF.clear()


# The world: the puzzle p (day 10th, grid G), a host h1 the next day with an image, a host h2 15 days later (out of the window),
# a host h3 empty (withdrawn), and other puzzles.
arts = [article("p", D(1983, 3, 4), G), article("h1", D(1983, 3, 5), H), article("h2", D(1983, 3, 20), H),
        article("h3", D(1983, 3, 6), H), article("q1", D(1983, 3, 3), K), article("q2", D(1983, 3, 8), K),
        article("h4", D(1983, 3, 7), H), article("h5", D(1983, 3, 4), H), article("h6", D(1983, 3, 3), H)]
t._ARTICLES[CACHE] = arts
host("h1", ["zone3_full.png"])
host("h2", ["zone3_full.png"])
host("h3", [])
for lagged in ("h4", "h5", "h6"):  # a lag of 3, 0 and -1: no host
    host(lagged, ["zone1_full.png"])
forget()
got = t.wide_hosts(CACHE / "p", D(1983, 3, 4), CACHE, arts)
assert [d.name for _, d in got] == ["h1"], got  # h2 is 16 days out, h3 holds no image, h4-h6 are at lags of 3, 0 and -1
assert t.wide_seen(CACHE / "p", D(1983, 3, 4), CACHE, arts) == "h1:2026-12-10T10:00:00+00:00/1"
assert t.wide_seen(CACHE / "q2", D(1984, 1, 1), CACHE, arts) == "-"  # nothing near: recorded as a read that saw none
assert not t.wide_moved("h1:2026-12-10T10:00:00+00:00/1", "p", CACHE, arts)
host("h1", ["zone3_full.png"], fetched="2026-12-11T10:00:00+00:00")  # fetched again
forget()
assert t.wide_moved("h1:2026-12-10T10:00:00+00:00/1", "p", CACHE, arts)
assert t.wide_moved("-", "p", CACHE, arts)  # a read that saw no host, one arrives
assert not t.wide_moved("", "p", CACHE, arts)  # a read from before the record stands (zone_reader_old's)
host("h3", ["zone1_full.png"])  # another host in the window, once the listing is read again
forget()
assert "h3:" in t.wide_seen(CACHE / "p", D(1983, 3, 4), CACHE, arts)

# wide_zone with the block fits put in by hand: FITS[(image name, grid rows)] -> (agreement, blocks_sure).
FITS = {}
FILLED = {}


def fake_fits(gray, grid, rivals):
    mine = FITS.get((gray, tuple(grid)), (0.5, False))
    return mine, [FITS.get((gray, tuple(t.zone_grid(r))), (0.5, False)) for r in rivals
                  if t.zone_grid(r) and len(t.zone_grid(r)) == len(grid) and t.zone_grid(r) != list(grid)]


t.zone_gray = lambda path, n: path.name
t.zone_fits = fake_fits
t.zone_filled = lambda gray, grid: FILLED.get(gray, True)
t.zone_heading_of = lambda d: None
img = "zone3_full.png"
forget()
host("h1", [img])
host("h3", [])
arts = [article("p", D(1983, 3, 4), G), article("h1", D(1983, 3, 5), H), article("q1", D(1983, 3, 3), K), article("q2", D(1983, 3, 8), K)]
t._ARTICLES[CACHE] = arts
FITS[(img, tuple(G))] = (1.0, True)


def wide():
    forget()
    return t.wide_zone(CACHE / "p", G, D(1983, 3, 4), "English cryptic", CACHE, arts)


# The image fits p surely and no other puzzle of the window has its grid or fits as surely: p's, at a lag of one.
found, shared, best = wide()
assert found and found[1].name == "h1" and found[0].name == img and shared == 0, (found, shared)
# Another puzzle of the window with the very grid (the host's own, here) leaves the image anybody's: refused.
arts[1] = article("h1", D(1983, 3, 5), G)
found, shared, best = wide()
assert found is None and shared == 1, (found, shared)
arts[1] = article("h1", D(1983, 3, 5), H)
# One that is another grid but fits as surely is a rival: refused.
FITS[(img, tuple(K))] = (0.99, True)
assert wide()[0] is None
FITS[(img, tuple(K))] = (0.7, False)
assert wide()[0] is not None
# A twin 12 days from the host is in the window too; one 13 days off is not.
arts.append(article("far", D(1983, 3, 17), G))
assert wide()[0] is None
arts[-1] = article("far", D(1983, 3, 18), G)
assert wide()[0] is not None
# An image not surely p's blocks, or one with no letters in the lights, is refused.
FITS[(img, tuple(G))] = (0.9, False)
assert wide()[0] is None
FITS[(img, tuple(G))] = (1.0, True)
FILLED[img] = False
assert wide()[0] is None
FILLED.clear()
# A host's heading that names another series is not looked in.
t.zone_heading_of = lambda d: ("australian",)
assert wide()[0] is None
t.zone_heading_of = lambda d: ()
assert wide()[0] is not None
t.zone_heading_of = lambda d: None

# find_solution_zone: the paired article gives nothing (no solution image in it), so the wide search finds the image in another
# host; a pair whose article id is no number (h9) is no pair.
t._PAIRS.clear()
t._FETCHED.clear()
(SOL / "pairs.tsv").write_text("canberra-830304\th9\t1983-03-04\tlag4\ncanberra-830305\t999\t1983-03-05\n")
forget()
zone, why, missing = t.find_solution_zone(CACHE / "p", G, D(1983, 3, 4), CACHE, arts, "canberra-830304")
assert zone and zone[1].name == "h1", (zone, why)
forget()
zone, why, missing = t.find_solution_zone(CACHE / "p", G, D(1983, 3, 4), CACHE, arts, "canberra-830305")
assert zone and zone[1].name == "h1", (zone, why)  # the pair 999 has no image: the wide search still looks
FITS[(img, tuple(G))] = (0.8, False)
forget()
zone, why, missing = t.find_solution_zone(CACHE / "p", G, D(1983, 3, 4), CACHE, arts, "canberra-830304")
assert zone is None and why.startswith("no solution zone matches its blocks (best 0.80"), (zone, why)
FITS[(img, tuple(G))] = (1.0, True)

# The reread reasons: a failed read of an older reader is due once, a filed one never, an image arriving moves it again.
row = {"id": "canberra-830304", "article": "p", "inputs": "x", "zoneAt": "2026-12-10T20:00:00+00:00", "zoneReader": 2,
       "zone": "no solution zone in the cache for it", "zonePair": ""}
assert ftp.due_reason(row, "x", None, short=True) == ftp.SOLUTION_ZONE_READ
row["zoneReader"] = t.ZONE_READER
assert ftp.due_reason(row, "x", None, short=True) is None
ok = {"id": "canberra-830305", "article": "p", "inputs": "x", "zoneAt": "2026-12-10T20:00:00+00:00", "zoneReader": 2, "zoneHost": "h1"}
assert ftp.due_reason(ok, "x", None, short=True) is None  # a read that found a zone is not a failure
forget()
row["zoneWide"] = t.wide_seen(CACHE / "p", D(1983, 3, 4), CACHE, arts)
assert ftp.due_reason(row, "x", None, short=True) is None
host("h1", [img, "zone4_full.png"])  # an image of the window arrives
forget()
assert ftp.due_reason(row, "x", None, short=True) == ftp.SOLUTION_ZONE_READ
row["zoneWide"] = t.wide_seen(CACHE / "p", D(1983, 3, 4), CACHE, arts)
assert ftp.due_reason(row, "x", None, short=True) is None
# The failure's ledger fields carry the record.
assert ftp.zone_marks({"zone": "x", "zonePair": "", "zoneWide": "h1:a/1"})["zoneWide"] == "h1:a/1"
print("ok")
