#!/usr/bin/env python3
# Does the filer check a Nation puzzle's clues against archive.org's page text before saving, take a reader's whole clue where it
# is the archive's words, hold the clue where none is, and leave the read alone where the text is absent, slow or too poor?
#
#     python3 tests/test_nation_page_check.py
#
# nation-1253's three cut clues (see test_nation_djvu_check.py) on the same synthetic page text, readers stood in for by
# mend_garbled_clues.held_clues; no network, no cache.
import os
import sys
import tempfile
import urllib.error
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import http_fetch
import mend_garbled_clues as mg
import nation_key as nk

fails = []


def check(name, got, want):
    if got == want:
        print(f"  ok: {name}")
    else:
        fails.append(name)
        print(f"FAIL: {name}: got {got!r}, want {want!r}")


PAGE = """THE NATION/June 10, 1968

ACROSS:

22 and 24 down. Does it imply trouble
for the scrub team? (10, 4)

23 Evidence of cold coming back, as the
title shows. (4)

25 Once unrecognizeable, born about the
Tertiary period, in part. (7)

DOWN:

1 What one has to go through to call
Paris! (7, 8)
2 A number found in red and indigo? (7)
3 Game where you might get beat up (4)
4 The ones below are of older design.
5 Cuts out certain duties, perhaps. (7)
7 A child's protection lies in a sort of

23, especially when one drinks like
one. (7)

8 The Third Amendment says they can't
make your this! (9,6)
24 See 22 across

SOLUTION TO PUZZLE NO. 1252

ACROSS: 1 Cocoanut custard; 9 Ugric.
"""
TEXT = "earlier page text\n" * 3 + PAGE


def entry(n, d, text):
    return {"number": n, "direction": d, "clue": {"text": text}}


def puzzle(clues):
    return {"number": 1253, "entries": [entry(n, d, t) for (n, d), t in clues.items()]}



def make(clues):
    return {"id": "nation-1253", "date": "1968-06-10", "number": 1253, "entries": [entry(n, d, t) for (n, d), t in clues.items()]}


GOOD = {(22, "across"): "Does it imply trouble for the scrub team?", (23, "across"): "Evidence of cold coming back, as the title shows.",
        (25, "across"): "Once unrecognizeable, born about the Tertiary period, in part.",
        (1, "down"): "What one has to go through to call Paris!", (2, "down"): "A number found in red and indigo?",
        (3, "down"): "Game where you might get beat up", (4, "down"): "The ones below are of older design.",
        (5, "down"): "Cuts out certain duties, perhaps.",
        (7, "down"): "A child's protection lies in a sort of 23, especially when one drinks like one.",
        (8, "down"): "The Third Amendment says they can't make your this!", (24, "down"): "See 22"}
BAD = {**GOOD, (4, "down"): "The", (7, "down"): "A child's protection lies in a sort of 23, especially one.",
       (24, "down"): "See where you might get beat up"}
# our readers: both whole for 4-down and 7-down, none holds 24-down whole
READERS = {"4-down": {"A": GOOD[(4, "down")]}, "7-down": {"A": GOOD[(7, "down")], "B": BAD[(7, "down")]}}

real = (nk.page_check, mg.held_clues, mg.readings)
nk.page_check = lambda p, texts=None: real[0](p, {"nation206jannewy": TEXT})
mg.readings = lambda *a, **k: {}
mg.held_clues = lambda puzzle, listings: READERS
try:
    out = fa.nation_checked({"cause": "x"}, make(BAD))
    check("a clue a reader holds as the archive prints it takes the reader's text (the two sources)",
          out["nationMended"], {"4-down": ["The", GOOD[(4, "down")]], "7-down": [BAD[(7, "down")], GOOD[(7, "down")]]})
    check("a clue no reader holds whole holds the puzzle", out["cutClues"], ["24-down"])
    p = make(BAD)
    fa.nation_checked({}, p)
    check("the puzzle's own clue text is the reader's", {e["number"]: e["clue"]["text"] for e in p["entries"] if e["direction"] == "down"}[4],
          GOOD[(4, "down")])
    again = fa.nation_checked({"cutClues": ["3-down"]}, make(BAD))
    check("an earlier cut clue stays held", again["cutClues"], ["24-down", "3-down"])
    ok = fa.nation_checked({}, make(GOOD))
    check("the corrected file is checked and untouched", (ok["nationCheck"], "cutClues" in ok, "nationMended" in ok), ("ok", False, False))
    poor = "PUZZLE page noise\nACROSS:\n22 and 24 down. Does it imply trouble\nfor the scrub team? (10, 4)\n\nSOLUTION TO PUZZLE NO. 1252"
    nk.page_check = lambda p, texts=None: real[0](p, {"nation206jannewy": poor})
    check("page text that compares few clues gives no verdict and no hold", "cutClues" in fa.nation_checked({}, make(BAD)), False)
    nk.page_check = lambda p, texts=None: real[0](p, {})
    none = fa.nation_checked({}, make(BAD))
    check("no page text: filed as today, the check noted as not done", (none["nationCheck"], "cutClues" in none), ("page text not available", False))
    nk.page_check = lambda p, texts=None: ({}, "check failed: OSError")
    check("a check that fails is noted, the read goes on", fa.nation_checked({}, make(BAD))["nationCheck"], "check failed: OSError")
finally:
    nk.page_check, mg.held_clues, mg.readings = real

# a slow or failing fetch: one bounded try, noted, not tried again within FAIL_WAIT, nothing raised
calls = []
def slow(url, **kw):
    calls.append(kw)
    raise TimeoutError("timed out")
real_bytes, real_cache = http_fetch.polite_bytes, nk.CACHE
http_fetch.polite_bytes = slow
with tempfile.TemporaryDirectory() as tmp:
    nk.CACHE = Path(tmp)
    check("a timed-out fetch gives no text", nk.bounded_text("nation206jannewy"), None)
    check("the try was bounded and had no retries", (calls[0].get("timeout"), calls[0].get("backoff")), (nk.FETCH_WAIT, ()))
    check("the second ask does not fetch again", (nk.bounded_text("nation206jannewy"), len(calls)), (None, 1))
    http_fetch.polite_bytes = lambda url, **kw: (_ for _ in ()).throw(urllib.error.HTTPError(url, 404, "gone", None, None))
    check("an item archive.org has no text of is cached empty", (nk.bounded_text("nope"), (Path(tmp) / "nope.txt").read_bytes()), ("", b""))
    http_fetch.polite_bytes = lambda url, **kw: b"cached words"
    (Path(tmp) / "nation206jannewy.failed").touch()
    os.utime(Path(tmp) / "nation206jannewy.failed", (0, 0))
    check("an old failure is tried again and cached", (nk.bounded_text("nation206jannewy"), (Path(tmp) / "nation206jannewy.txt").exists()),
          ("cached words", True))
http_fetch.polite_bytes, nk.CACHE = real_bytes, real_cache

print(f"{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
