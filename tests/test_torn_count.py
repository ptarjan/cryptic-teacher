#!/usr/bin/env python3
"""fa.torn_count_held: a clue ending on a bracketed count torn at the line end ("(two words -- 5,") is kept as the
print's own (asPrinted) with one reading, when the figures fit the grid's light lengths. Plain script.

    python3 tests/test_torn_count.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
import ocr_clues

BAD = 0


def check(name, got, want):
    global BAD
    if got != want:
        BAD += 1
        print(f"FAIL {name}: got {got!r}, want {want!r}", file=sys.stderr)


check("count opening only", fa.torn_count_held("Roundheads (two", 9), ["(two"])
check("two words, one figure", fa.torn_count_held("Roundheads (two words—5", 9), ["(two"])
check("spaced dash and comma", fa.torn_count_held("A flap seen as a shaky affair (two words — 5,", 9), ["(two"])
check("hyphen dash", fa.torn_count_held("Surly (three words-4,3,", 11), ["(three"])
check("figures within the light", fa.torn_count_held("Roundheads (two words—12,", 9), [])
check("every part read but short of the light", fa.torn_count_held("Roundheads (two words—5,3", 9), [])
check("every part read, fills the light", fa.torn_count_held("Roundheads (two words—5,4", 9), ["(two"])
check("more parts than the number word", fa.torn_count_held("Roundheads (two words—1,2,3", 9), [])
check("an ordinary bracket", fa.torn_count_held("Roundheads (that is) and (more", 9), [])
check("a closed count", fa.torn_count_held("Roundheads (two words—5,4)", 9), [])
check("text after the count", fa.torn_count_held("Roundheads (two words—5 and more", 9), [])
check("no bracket", fa.torn_count_held("Roundheads", 9), [])
# the filer's refusal clears once the print's token is held
text = "Roundheads (two words—5"
check("refused as it stands", bool(ocr_clues.unfit(text, None, 9, ())), True)
check("kept as printed", ocr_clues.unfit(text, None, 9, fa.torn_count_held(text, 9)), None)
sys.exit(1 if BAD else 0)
