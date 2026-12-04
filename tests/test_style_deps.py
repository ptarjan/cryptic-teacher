#!/usr/bin/env python3
# Does a style-profile edit re-make only its own series' rows?
#
#     python3 tests/test_style_deps.py
#
# tools/data/style_profiles.json was hashed whole into every row key of the maps
# that reach it, so each of the 9 edits in 33 hours re-made ~100,000 rows. For
# the maps in row_cache.STYLE the bands are left out of the code key
# (style_profile.bands is opaque) and each row carries style_profile.series_hash
# of its own id in its deps. Here:
#   - every band is selected by series alone (a band is a series list or "*"),
#     so a row's hash covers every band that could match it
#   - for those maps the JSON is no longer in the key and bands() is not reached;
#     for a map not listed it still is
#   - editing a Times band moves a Times row's hash and no Guardian row's;
#     editing a no-series band moves both
#   - each listed map's deps function carries the hash of its own row's id
import json
import shutil
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import code_reach
import difficulty
import fetch_puzzle
import og_list
import row_cache
import series as series_meta
import style_profile as S

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


JSON = S.DATA.name
BANDS = S.bands()

# 1. Every band is selected by series alone.
def by_series(b, series):
    return b.get("series", "*") == "*" or series in b["series"]


every_series = sorted(series_meta.SERIES) + ["authored", "unknown"]
leaks = [(b["id"], s, d, p, n) for b in BANDS for s in every_series
         for d in (None, "1930-06-01", "1950-01-01", "2016-01-01", "2020-01-01")
         for p in (False, True) for n in (False, True)
         if S._matches(b, s, d, p, n) and not by_series(b, s)]
check("every band that matches a puzzle is one series_hash covers", not leaks)

# 2. The JSON is no part of the key of a listed map, and still is of the others.
MAPS = {("fetch_puzzle", "index_row"): {"index_row", "index_row_deps"},
        ("difficulty", "difficulty_row"): {"difficulty_row", "difficulty_row_deps", "_load_clue_inputs"},
        ("difficulty", "check_row"): {"check_row", "check_row_deps", "_load_clue_inputs"},
        ("og_list", "card_row"): {"card_row", "blog_deps"}}
check("the maps tested are the maps listed", set(MAPS) == row_cache.STYLE)
for (module, fn), roots in MAPS.items():
    keyed = {p.name for p in row_cache.keyed_inputs(module, roots)[0]}
    reached = code_reach.reach(module, set(roots), opaque=row_cache.opaque_for(module, roots))
    check(f"{module}.{fn}: {JSON} is not in the row key", JSON not in keyed)
    check(f"{module}.{fn}: style_profile.bands is not reached", ("style_profile", "bands") not in reached)
    check(f"{module}.{fn}: the matching code still is", ("style_profile", "resolve") in reached)
    plain = code_reach.reach(module, set(roots), opaque=code_reach.TRANSPORT)
    check(f"{module}.{fn}: without the opaque it would be keyed on the JSON", ("style_profile", "bands") in plain)
check("a map not listed is still keyed on the JSON",
      JSON in {p.name for p in row_cache.keyed_inputs("showcase", {"_file_facts", "_file_facts_deps"})[0]})

# 3. An edit to a Times band, then to a band that names no series.
tmp = Path(tempfile.mkdtemp())
real_data = S.DATA


def hashes(edit):
    doc = json.loads(real_data.read_text(encoding="utf-8"))
    edit(doc["profiles"])
    S.DATA = tmp / JSON
    S.DATA.write_text(json.dumps(doc), encoding="utf-8")
    S.bands.cache_clear()
    S._series_hash.cache_clear()
    return {pid: S.series_hash(pid) for pid in ("times-30000", "cryptic-30000", "nation-100", "azed-1", "authored-1")}


try:
    base = hashes(lambda bands: None)
    times_band = next(b for b in BANDS if b.get("series") != "*" and "times" in b["series"] and "nation" not in b["series"])
    edited = hashes(lambda bands: next(b for b in bands if b["id"] == times_band["id"]).update(label="edited"))
    check("a Times band edit moves a Times row's hash", edited["times-30000"] != base["times-30000"])
    check("and no other series'", all(edited[p] == base[p] for p in base if not p.startswith("times")))
    free = next(b for b in BANDS if b.get("series", "*") == "*")
    edited = hashes(lambda bands: next(b for b in bands if b["id"] == free["id"]).update(label="edited"))
    check("a no-series band edit moves every row's hash", all(edited[p] != base[p] for p in base))
    added = hashes(lambda bands: bands.append({"id": "x", "series": ["nation"], "flags": []}))
    check("a band added for one series moves that series' rows only",
          added["nation-100"] != base["nation-100"] and all(added[p] == base[p] for p in base if not p.startswith("nation")))
finally:
    S.DATA = real_data
    S.bands.cache_clear()
    S._series_hash.cache_clear()
    shutil.rmtree(tmp, ignore_errors=True)

# 4. Each listed map's deps carry the hash of its own row's id.
real_hash = S.series_hash
S.series_hash = lambda pid: f"style:{pid}"
fetch_puzzle.sidecar_blob = lambda path: "blob"
fetch_puzzle.puzzle_tags.blogged_ninas = lambda: set()
fetch_puzzle.shim_path = lambda path: path
fetch_puzzle.shim_record.md5 = lambda path: "md5"
import shape_queue
shape_queue.listed_ids = lambda pid: ()
difficulty.blog_fact_hashes = lambda: {}
og_list._blog_hashes = lambda: {}
try:
    for pid in ("times-1", "cryptic-2"):
        path = Path(f"{pid}.json")
        for name, deps in {
                "index_row": fetch_puzzle.index_row_deps(path, {"id": pid}),
                "difficulty_row": difficulty.difficulty_row_deps(path, (None, (pid, False, None))),
                "check_row": difficulty.check_row_deps(path, {"pid": pid}),
                "card_row": og_list.blog_deps(path, None)}.items():
            check(f"{name}: the deps of {pid} carry its series hash", f"style:{pid}" in deps)
finally:
    S.series_hash = real_hash

sys.exit(1 if fails else 0)
