#!/usr/bin/env python3
# The page's competition small print read into a clue goes, and a write that
# still holds it is refused.
#
#     python3 tests/test_small_print.py
#
# mephisto-1955 2-down was filed as "Very good pros turning over plan The
# editor's declslon is final In all cases, to Mephisto 1955, The Sunday Times,
# correct solutions opened win". tools/small_print.py cuts that on every write
# (fetch_puzzle.write_puzzle_file) and puzzle_integrity.check_new_small_print
# refuses it in a changed clue; a clue that only mentions an editor or a
# dictionary stands.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import puzzle_integrity
import small_print

fails = 0


def check(name, got, want):
    global fails
    if got == want:
        print(f"  ok: {name}")
    else:
        fails += 1
        print(f"  FAIL: {name}\n    want {want!r}\n    got  {got!r}")


CUT = [
    ("entry form, misspelt",
     "Very good pros turning over plan The editor's declslon is final In all cases, to Mephisto 1955, The Sunday Times, correct solutions opened win",
     "Very good pros turning over plan"),
    ("entry form with a prize",
     "A bit of fungus tore eelpouts to Mephisto 2307. The Sunday Times, solutions opened win £20",
     "A bit of fungus tore eelpouts"),
    ("entry form, newspaper torn at its comma",
     "Expressed surprise after large boat to Mephisto 2323, The Sunday Times,", "Expressed surprise after large boat"),
    ("reference note", "Ruth, say, as a girlfriend? The Chambers Dictionary is the reference for all solutions except proper nouns",
     "Ruth, say, as a girlfriend?"),
    ("reference note with a year", "Pillowcase always black at top The chambers Dictionary, 1993, is the reference for all solutions except proper nouns",
     "Pillowcase always black at top"),
    ("words used", "Relax, about one, and smoke All words used are in, or are regularly derived from, entries in Chambers Dictionary, 1993",
     "Relax, about one, and smoke"),
    ("torn note", "Further very boring acceleration The chambers dictionary,", "Further very boring acceleration"),
    ("page footer", "Short train winding to US city displays cowcatcher? The editor's decision is final in all cases. Compt",
     "Short train winding to US city displays cowcatcher?"),
    ("solution panel heading", "What a pity this isn't quite true! Mephisto Crossword No", "What a pity this isn't quite true!"),
    ("last week's solution heading", "Hotel servant misdirected Solution to No 3318 way to lifts", "Hotel servant misdirected way to lifts"),
    ("solution heading in capitals", "settled in novel fashion by SOLUTION TO CROSSWORD128 Frank Wellborn", "settled in novel fashion by Frank Wellborn"),
    ("saturday's prize note", "Letter left in European skiing The solution to Saturday's Prize area", "Letter left in European skiing area"),
    ("running head", "Earl's blood left in upturned bath CROSSWORD No", "Earl's blood left in upturned bath"),
    ("subscription coupon", "A small hollow novelist I would like to subscribe to the TLS saving of 26% on the UK cover price.", "A small hollow novelist"),
    ("print in the middle", "Cockney tricks in famous The editor's decision is final in all cases, horse race",
     "Cockney tricks in famous horse race"),
]
print("the small print is cut")
for name, text, want in CUT:
    check(name, small_print.cut(text), want)

print("a clue's own words stand")
for text in ["Birds seen in tropical America (also seen in Chambers)", "Partner in lawsuits strengthened chambers",
             "Illicit whiskey (term for it even in Chambers)", "Closing date for journalist's dull column",
             "Drink editor decisively finished off", "Chambers English work affected person", "There may be a dramatic solution to such riddles.",
             "Simple solution to this Christie title?"]:
    check(text, small_print.cut(text), text)

print("an annotation's offsets move with the cut")
entry = {"clue": {"text": "Middle The editor's decision is final in all cases, horse race", "enumeration": "6"},
         "annotation": {"definitions": [{"at": 7 + 48, "length": 5}]}}
text = entry["clue"]["text"]
new, at = small_print.mapper(text)
check("a position after the cut", new[at[text.index("horse")]:at[text.index("horse")] + 5], "horse")

print("the write gate refuses a changed clue, not a held one")


def puzzle(text):
    return {"id": "mephisto-1955", "entries": [{"number": 2, "direction": "down", "position": {"x": 0, "y": 0},
                                                "length": 9, "clue": {"text": text, "enumeration": "9"}}]}


dirty, clean = puzzle(CUT[0][1]), puzzle(CUT[0][2])
flags = []
puzzle_integrity.check_new_small_print(None, dirty, flags)
check("a new clue holding it is a finding", [(f[0], "2-down" in f[2]) for f in flags], [("SHAPE", True)])
flags = []
puzzle_integrity.check_new_small_print(dirty, dirty, flags)
check("a clue the held file has is left", flags, [])
flags = []
puzzle_integrity.check_new_small_print(None, clean, flags)
check("a cut clue passes", flags, [])
done = small_print.mend(dirty)
check("mend cuts in place", dirty["entries"][0]["clue"]["text"], CUT[0][2])
check("mend reports the clue", len(done), 1)

print("small_print: all checks passed" if not fails else f"small_print: {fails} FAILED")
raise SystemExit(1 if fails else 0)
