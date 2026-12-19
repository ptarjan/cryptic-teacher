#!/usr/bin/env python3
# Does a light a reading leaves bad take the clue of the stored unfiled copy (UNION_READS), only where a cached reader prints the same
# words, closed by the light's count, with no word OCR made up and no clean source of other words?
#
#     python3 tests/test_union_reads.py
#
# Pure functions on made-up puzzles, in memory: a fake HOME, nothing written. The cached readers are a stub of
# mend_garbled_clues.readings/times_readings/held_clues (no rapid file is put).
import _path  # puts tools/ on sys.path
import copy
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="union_reads_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.join(ROOT, "tools"))

import file_archive_org_puzzles as fa
import mend_garbled_clues as mg

fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


WORDS = ["Garden", "Bird", "Stone", "Silver", "Winter", "Quiet", "Harbour", "Orchard", "Candle", "Ribbon", "Meadow", "Lantern"]
TEXTS = [f"{w} {WORDS[(i + 3) % 12].lower()} that sounds like trouble" for i, w in enumerate(WORDS)]


def entry(n, text):
    return {"number": n, "direction": "across", "position": {"x": 0, "y": n}, "length": 5, "solution": "ABCDE",
            "clue": {"text": text, "enumeration": "5"} if text else {"missing": True}}


def puzzle(texts):
    return {"id": "times-9999", "number": 9999, "date": "1950-01-01", "dimensions": {"cols": 15, "rows": 15},
            "source": {"publisher": "Times", "acquiredBy": fa.TOOL}, "solutions": {"origin": "unsolved"},
            "entries": [entry(i + 1, t) for i, t in enumerate(texts)]}


def clue(p, lid):
    return next((e.get("clue") or {}).get("text") or "" for e in p["entries"] if fa.entry_id(e) == lid)


READERS = {}


def stub():
    """mend_garbled_clues.readings/held_clues answer from READERS: {light: {reader: text}}, each closed on the light's count 5."""
    mg.readings = lambda key, crops=None, most=99: {"stub": {}}
    mg.times_readings = lambda key, crops=None, most=99: []
    mg.held_clues = lambda puzzle, listings, counts=None: copy.deepcopy(READERS)


stub()
verdict = {"cutKey": "1950-01-01_9999"}
BAD = "1-across"          # blank in the reading
GARBLED = "4-across"      # a word OCR made up
reading = list(TEXTS)
reading[0] = ""
reading[3] = TEXTS[3].replace("trouble", "troub1ele")
read = puzzle(reading)
stored = puzzle(TEXTS)

# 1. the copy and one reader print the blank light alike: the copy's clue is laid
READERS.clear(); READERS[BAD] = {"en5": TEXTS[0]}
got, laid = fa.union_reads(read, stored, dict(verdict))
check("copy and a reader lay a blank light", laid == [BAD] and clue(got, BAD) == TEXTS[0], (laid, clue(got, BAD)))
check("the reading itself is not changed", clue(read, BAD) == "")

# 2. the copy alone: no second reading, the light stays blank
READERS.clear()
got, laid = fa.union_reads(read, stored, dict(verdict))
check("the copy alone lays nothing", laid == [] and clue(got, BAD) == "", laid)

# 3. two readers of one engine and no copy: no clue (they share their slips)
READERS.clear(); READERS[BAD] = {"ch": TEXTS[0], "en5": TEXTS[0]}
got, laid = fa.union_reads(read, None, dict(verdict))
check("two readers and no copy lay nothing", laid == [] and clue(got, BAD) == "", laid)

# 4. a clean reader of other words disputes it: the light stays
READERS.clear(); READERS[BAD] = {"ch": TEXTS[0], "other": "Quite another clue entirely here"}
got, laid = fa.union_reads(read, stored, dict(verdict))
check("a clean dispute lays nothing", BAD not in laid and clue(got, BAD) == "", laid)

# 5. the copy's clue is garbled the way the reader's is: no clue
READERS.clear(); READERS[BAD] = {"ch": "Garden harbour thta sounds lzke trouble"}
mangled = puzzle(TEXTS); mangled["entries"][0]["clue"]["text"] = "Garden harbour thta sounds lzke trouble"
got, laid = fa.union_reads(read, mangled, dict(verdict))
check("a shared garble is no clue", laid == [] and clue(got, BAD) == "", laid)

# 6. a copy of another puzzle (other number) is no source
READERS.clear(); READERS[GARBLED] = {"ch": TEXTS[3]}
other = puzzle(TEXTS); other["number"] = 1
got, laid = fa.union_reads(read, other, dict(verdict))
check("a copy of another puzzle is no source", laid == [], laid)

# 7. a light that has words keeps them: the copy's clue that loses one of them is not laid, one that mends a garbled word is
READERS.clear(); READERS[GARBLED] = {"ch": TEXTS[3]}
got, laid = fa.union_reads(read, stored, dict(verdict))
check("copy and a reader mend a garbled light", GARBLED in laid and clue(got, GARBLED) == TEXTS[3], (laid, clue(got, GARBLED)))
short = puzzle(TEXTS); short["entries"][3]["clue"]["text"] = "Winter that sounds like"
READERS.clear(); READERS[GARBLED] = {"ch": "Winter that sounds like"}
got, laid = fa.union_reads(read, short, dict(verdict))
check("a clue that loses the words is not laid", laid == [] and clue(got, GARBLED) == reading[3], (laid, clue(got, GARBLED)))

# 8. join_copy: with the lights laid the reading is whole, and the verdict says so; off, it stays as it was
READERS.clear(); READERS[BAD] = {"en5": TEXTS[0]}; READERS[GARBLED] = {"ch": TEXTS[3]}
v = dict(verdict)
joined = fa.join_copy(read, stored, v)
check("join_copy lays both lights", sorted(v.get("unionReads") or []) == [BAD, GARBLED] and fa.complete(joined), v)
fa.UNION_READS = False
v = dict(verdict)
check("off: nothing laid", "unionReads" not in v and not fa.complete(fa.join_copy(read, stored, v)))
fa.UNION_READS = True

sys.exit(1 if fails else 0)
