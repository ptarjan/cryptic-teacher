#!/usr/bin/env python3
# fetch_puzzle._merge_rows (the index step for newly fetched or changed puzzles) reads a
# puzzle's enjoyment word from the ratings as they stand, never from its old index row: a word
# kept from the row would outlive its rating when tools/data/enjoyment.json moves (it does daily).
#
#     python3 tests/test_merge_rows_joy.py
import _path  # puts tools/ on sys.path
import sys

import fetch_puzzle as F

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print("ok  ", what)
    else:
        fails += 1
        print(f"FAIL {what}: want {want!r}, got {got!r}")


def row(n, **extra):
    return {"id": f"times-{n}", "series": "times", "number": n, "date": f"2024-01-{n:02d}", "tags": [], **extra}


# Old index: 1 was loved, 2 was liked, 3 had no word, 4 changed on disk.
index = {"puzzles": [row(4, joy="mixed", difficulty={"band": "hard"}), row(3, difficulty=None),
                     row(2, joy="liked", difficulty=None), row(1, joy="loved", difficulty=None)],
         "unlisted": [], "reprints": [], "papers": {}, "groups": {}, "latest": "times-4"}
written = []
F.index_rows = lambda files: [row(4), row(5)]   # 4 re-read from its file, 5 newly fetched
F.write_index = written.append
F.stamp_annotated = lambda rows, before, today=None: None
# Now: 1 lost its rating, 2 kept it, 3 earned one, 4 changed its word, 5 (new) has one.
F.enjoyment.ratings = lambda data=None: {"times-2": "liked", "times-3": "loved", "times-4": "average", "times-5": "loved"}

F._merge_rows(index, ["times-4", "times-5"])
got = {r["id"]: r.get("joy") for r in written[0]["puzzles"]}
check("a rating that has gone leaves no word on an old row", None, got["times-1"])
check("an old row keeps the word the ratings still give it", "liked", got["times-2"])
check("an old row that earned a rating gets its word", "loved", got["times-3"])
check("a re-read row takes today's word, not its old row's", "average", got["times-4"])
check("a newly fetched puzzle's row gets its word", "loved", got["times-5"])
check("a re-read row keeps its difficulty", {"band": "hard"}, [r for r in written[0]["puzzles"] if r["id"] == "times-4"][0]["difficulty"])
check("no row says joy without a rating", [], [r["id"] for r in written[0]["puzzles"] if "joy" in r and r["id"] not in F.enjoyment.ratings()])

sys.exit(1 if fails else 0)
