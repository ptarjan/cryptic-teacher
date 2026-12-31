#!/usr/bin/env python3
# Two write gates and what a print may say all the same:
#     python3 tests/test_printed_repeats.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ocr_clues
import source_rows

fails = []


def same(what, got, want):
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


def light(number, count, length, **clue):
    return {"number": number, "direction": "down", "length": length,
            "clue": {"text": "Cut", **({"enumeration": count} if count else {}), **clue}}


def repeats(*entries):
    return source_rows.duplicated_clues(list(entries), one_list=True)


# "18 Cut (7)" and "19 Cut (6)" are two printed clues; one line read twice is not
same("counts apart", repeats(light(18, "7", 7), light(19, "6", 6)), [])
pair = [["18-down", "19-down"]]
# Listener 3802's clues are digits and gaps, and the gaps tell them apart; the same ones on two lights are one line read twice
same("digits with other gaps", repeats(light(18, None, 4, text="_ 3 _ 8"), light(19, None, 5, text="_ 3 _ 8 _")), [])
same("digits with the same gaps", repeats(light(18, None, 4, text="_ 3 _ 8"), light(19, None, 4, text="_ 3  _ 8")), pair)
same("one count on two lights", repeats(light(18, "7", 7), light(19, "7", 6)), pair)
same("same count and length", repeats(light(18, "7", 7), light(19, "7", 7)), pair)
same("a count that fills no light", repeats(light(18, "7", 7), light(19, "6", 5)), pair)
same("a count from the grid", repeats(light(18, "7", 7), light(19, "6", 6, countFrom="grid")), pair)
same("no count", repeats(light(18, "7", 7), light(19, None, 6)), pair)

# A clue number inside a clue refuses it, unless the clue was seen printed on its scan
text = "You'll do well to put 4 into 3. How pointless"
same("unseen", (ocr_clues.bled(text) or "").startswith("holds a clue number and text"), True)
seen = source_rows.seen_print
source_rows.seen_print = lambda t: t == text
try:
    same("seen printed", ocr_clues.bled(text), None)
    same("other words stay refused", bool(ocr_clues.bled(text + " 9 Across the sea 22 Affected by")), True)
finally:
    source_rows.seen_print = seen

# The last number of a list joined by "&" names a light with the others: a reference, no clue run in
same("a list of lights", ocr_clues.bled("Where 18 (terminally) 1,2,14,22 & 25 Theme? Recce Paris!"), None)
same("a list opening the clue", ocr_clues.bled("1 and 25 Theme of the day"), None)
same("a count is no list", bool(ocr_clues.bled("Cat (5) 25 Affected by it")), True)
same("a number with no list", bool(ocr_clues.bled("Poles and 22 Affected by it")), True)

print("\n".join(fails) or "printed repeats: all checks passed")
sys.exit(1 if fails else 0)
