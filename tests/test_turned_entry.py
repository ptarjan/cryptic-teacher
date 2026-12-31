#!/usr/bin/env python3
"""Lights entered upside-down in an alphabet of signs (tools/turned_entry.py, Listener 2979)."""
import sys

import _path  # puts tools/ on sys.path
import genius_puzzles
import puzzle_integrity
import solve_packet
import turned_entry
from _check import got_want_below as same, fails

WORDS = "he has inserted half the Across and half the Down lights upside-down"
TURNED = {"words": WORDS, "signs": "utopian", "letters": "ABCDEFGHIKLMNOPQRSTUXY", "turns": ["AV", "DE", "GH", "IK", "MW", "NP", "OQ", "UX"]}
STEP = [{"op": "turnedOver"}]


def entry(number, y, answer, entered):
    return {"number": number, "direction": "across", "position": {"x": 0, "y": y}, "length": len(entered), "clue": {"text": "A wild cat."},
            "solution": entered, **({"alteration": {"from": answer, "steps": STEP}} if answer else {})}


def page(first=("LYNX", "UPYL"), says=f"However, {WORDS}.", second=(None, "LYNX"), **turned):
    return {"id": "x-1", "preamble": says, "turnedAlphabet": {**TURNED, **turned}, "dimensions": {"rows": 2, "cols": 4},
            "entries": [entry(1, 0, *first), entry(2, 1, *second)]}


def altered(puzzle):
    flags = []
    puzzle_integrity.check_alterations(puzzle, flags)
    return [why for _, _, why in flags]


same("the printed example, one light each way", altered(page()), [])
same("turned twice a word is itself", turned_entry.turned_over(TURNED, "UPYL"), "LYNX")
same("a turned A and M are no letters of the alphabet", turned_entry.turned_over(TURNED, "MAUD"), "EXVW")
same("nor has it a J to turn", turned_entry.turned_over(TURNED, "JUDO"), None)
same("a wrong sign is refused", altered(page(("LYNX", "UPYB"))), ["1-across: step 1 'turnedOver' does not turn LYNX into UPYB"])
same("reversed alone is refused", altered(page(("LYNX", "XNYL"))), ["1-across: step 1 'turnedOver' does not turn LYNX into XNYL"])
same("a turned sign with no word behind it", altered(page((None, "EXVW"))),
     ["1-across: EXVW has a turned sign, and no `alteration` says which answer it is upside-down"])
same("a letter the alphabet has not", altered(page(second=(None, "JINX"))), ["2-across: JINX has J, which no sign of the alphabet is, upright or turned"])
same("a preamble that turns nothing", altered(page(says="Lights are entered normally.", words="Lights are entered"))[0],
     "turnedAlphabet: the preamble does not have lights entered upside-down")
same("words the preamble has not", altered(page(words="Turn it all over")), ["turnedAlphabet: its `words` are not in the preamble"])
# the bad pair joins the good ones, or the page's own lights no longer turn into one another
same("a letter in two pairs", altered(page(turns=[*TURNED["turns"], "AE"])), ["turnedAlphabet: a letter is named twice in `letters` or `turns`"])
same("a pair of no letters", altered(page(turns=[*TURNED["turns"], "JZ"])), ["turnedAlphabet: a pair of `turns` has no letter of the alphabet"])
same("signs that stand after words the preamble has not", altered(page(shown="BC", after="these letters:")),
     ["turnedAlphabet: the words its signs stand `after` are not in the preamble"])
same("a fill's step is found", genius_puzzles.steps_for("LYNX", "UPYL", puzzle_integrity.fill_ops(page(), "1-across"), ops=puzzle_integrity.alteration_ops(page())), STEP)
plain = {k: v for k, v in page().items() if k != "turnedAlphabet"}
same("another page has no such step", "turnedOver" in puzzle_integrity.fill_ops(plain, "1-across"), False)
same("the solver is told", ["ENTERED UPSIDE-DOWN" in " ".join(solve_packet.figure_board_lines(p)) for p in (page(), plain)], [True, False])

sys.exit(1 if fails else 0)
