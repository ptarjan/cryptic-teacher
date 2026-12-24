#!/usr/bin/env python3
# A clue with the next clue's number and words spliced onto its end.
#
#     python3 tests/test_spliced_clues.py
#
# cryptic-20889 1-across was stored as "For part of speech, saying…: 5…"first
# rehearsal, please Cast to fall back…", 5-across's clue after its number.
# clue_repair.spliced cuts that, fetch_puzzle.mend_spliced_clues lays it on
# every write, puzzle_integrity.check_new_spliced refuses it in a changed
# clue; clues that merely repeat words are left alone.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import clue_repair
import fetch_puzzle
import puzzle_integrity

fails = 0


def check(name, got, want):
    global fails
    if got == want:
        print(f"  ok: {name}")
    else:
        fails += 1
        print(f"  FAIL: {name}\n    want {want!r}\n    got  {got!r}")


FIVE = "… \"First rehearsal, please! Cast to fall back …"
SPLICED = "For part of speech, saying…: 5…\"first rehearsal, please Cast to fall back…"
RIVALS = [(5, FIVE), (9, "Order a lord to a higher estate")]

print("the real case")
check("5-across's words are cut", clue_repair.spliced(SPLICED, RIVALS), "For part of speech, saying…")

print("near misses are left as they are")
for name, text, rivals in [
    ("a reference with no words after it", "See 5", RIVALS),
    ("a reference and a short quotation", "Like 5, first rehearsal please", RIVALS),
    ("another light's number", "Part of speech 9 first rehearsal please cast to fall back", RIVALS),
    ("words that differ", "Part of speech 5 first rehearsal, then cast to fall forward", RIVALS),
    ("a number leading the text", "5 first rehearsal please cast to fall back", RIVALS),
    ("a clue equal to its rival's (run together)", FIVE, [(5, FIVE)]),
    ("the same words under the same number", "Saying 5 first rehearsal, please cast to fall back", [(5, "Saying 5 first rehearsal, please cast to fall back")]),
    ("words that run on past the rival's", "Saying 5 first rehearsal please cast to fall back and more", RIVALS),
    ("two different rivals, no choice", SPLICED, RIVALS + [(5, FIVE.replace("back", "back up"))]),
]:
    check(name, clue_repair.spliced(text, rivals), text)

print("the write path")


def entry(n, d, text):
    return {"number": n, "direction": d, "position": {"x": n, "y": 0}, "length": 7,
            "clue": {"text": text, "enumeration": "7"}, "solution": "ABCDEFG"}


puzzle = {"id": "cryptic-20889", "entries": [entry(1, "across", SPLICED), entry(5, "across", FIVE),
                                             entry(2, "down", "See 5")]}
mended = fetch_puzzle.mend_spliced_clues(puzzle)
check("1-across is cut", mended["entries"][0]["clue"]["text"], "For part of speech, saying…")
check("5-across and See 5 stand", [e["clue"]["text"] for e in mended["entries"][1:]], [FIVE, "See 5"])
check("the count stays", mended["entries"][0]["clue"]["enumeration"], "7")
check("the input is not touched", puzzle["entries"][0]["clue"]["text"], SPLICED)
check("a clean puzzle comes back as it is", fetch_puzzle.mend_spliced_clues(mended), mended)

print("the check refuses a changed clue, not a held one")
flags = []
puzzle_integrity.check_new_spliced(None, puzzle, flags)
check("a new spliced clue is a finding", [(f[0], "1-across" in f[2]) for f in flags], [("SHAPE", True)])
flags = []
puzzle_integrity.check_new_spliced(puzzle, puzzle, flags)
check("a clue the held file has is left for the mend", flags, [])
flags = []
puzzle_integrity.check_new_spliced(None, mended, flags)
check("a mended puzzle passes", flags, [])

print("a clue whose words were found is no longer marked as printed without any")
found = {"id": "telegraph-9468", "entries": [entry(24, "down", "The song for those left"), entry(25, "across", "")]}
for e in found["entries"]:
    e["clue"].update(missing=True, missingNote="cut off")
found = fetch_puzzle.mend_found_words(found)
check("the marks go with words", sorted(found["entries"][0]["clue"]), ["enumeration", "text"])
check("and stay without", found["entries"][1]["clue"]["missing"], True)

print("spliced_clues: all checks passed" if not fails else f"spliced_clues: {fails} FAILED")
raise SystemExit(1 if fails else 0)
