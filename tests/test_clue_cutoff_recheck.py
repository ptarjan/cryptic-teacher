#!/usr/bin/env python3
# A withheld clue marked `recheck` is read off the page by the run, so its garbled text must not
# hold the puzzle out of the queue (times-1331 19-down and times-2078 1-down, 12-20).
#
#     python3 tests/test_clue_cutoff_recheck.py
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import clue_cutoff

fails = 0


def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print(f"FAIL {name}: got {got!r}, wanted {want!r}")


SPLICED = "Ruffian (anag.) (two lubber lay)"
REPEAT = "Knowing about monarch preserving business"


def light(n, text, sol, enum, **note):
    e = {"number": n, "direction": "down", "solution": sol, "clue": {"text": text, "enumeration": enum}}
    if note:
        e["annotationWithheld"] = {"why": "garbled", "clue": text} | note
    return e


def puzzle(*entries):
    return {"id": "x-1", "source": {"retrievedFrom": "newspaper"}, "entries": list(entries)}


def spliced(**note):
    return set(clue_cutoff.spliced_lights(puzzle(light(19, SPLICED, "FUNFAIR", "3,4", **note))))


def repeated(**note):
    return set(clue_cutoff.raw_suspects(puzzle(light(1, REPEAT, "CANNERY", "7", **note), light(2, REPEAT, "TIFF", "4"))))


check("a spliced clue holds its puzzle", spliced(), {"19-down"})
check("so does one only withheld", spliced(answer="FUNFAIR"), {"19-down"})
check("one marked for the page does not", spliced(recheck="the page scan is now shown"), set())
check("a mark written against another text is stale", spliced(clue="Other", recheck="the page scan is now shown"), {"19-down"})
check("a repeated clue is in doubt on both lights", repeated(), {"1-down", "2-down"})
check("only the marked light is let go", repeated(recheck="the page scan is now shown"), {"2-down"})

print("FAIL" if fails else "ok")
sys.exit(1 if fails else 0)
