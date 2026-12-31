#!/usr/bin/env python3
"""Answers entered in Morse (tools/morse_entry.py, Listener 941)."""
import sys

import _path  # puts tools/ on sys.path
import genius_puzzles
import morse_entry
import puzzle_integrity
import solve_packet
from _check import got_want_below as same, fails

SAYS = "Lights are to be entered in Morse\u2014the International Code being used."
STEP = [{"op": "morse"}]


def entry(number, y, answer, entered):
    return {"number": number, "direction": "across", "position": {"x": 0, "y": y}, "length": len(entered), "clue": {"text": "Backswing disease."},
            "solution": entered, **({"alteration": {"from": answer, "steps": STEP}} if answer else {})}


def page(first=("YAWS", "-.--.-.--..."), says=SAYS, words="Lights are to be entered in Morse", **more):
    return {"id": "x-1", "preamble": says, "symbols": True, "inMorse": {"words": words}, "dimensions": {"rows": 2, "cols": 12},
            "entries": [entry(1, 0, *first), entry(2, 1, "SKIP", "...-.-...--.")], **more}


def altered(puzzle):
    flags = []
    puzzle_integrity.check_alterations(puzzle, flags)
    return [why for _, _, why in flags]


same("the page as solved", altered(page()), [])
same("a wrong sign is refused", altered(page(("YAWS", "-.--.-.--..-"))), ["1-across: step 1 'morse' does not turn YAWS into -.--.-.--..-"])
same("signs with no word behind them", altered(page((None, "-.--.-.--..."))),
     ["1-across: -.--.-.--... is no word, and no `alteration` says which answer it is the Morse of"])
same("a preamble that says nothing of Morse", altered(page(says="Lights are to be entered in ink.", words="Lights are to be"))[0],
     "inMorse: the preamble does not have the answers entered in Morse")
same("words the preamble has not", altered(page(words="Enter it all in Morse")), ["inMorse: its `words` are not in the preamble"])
same("a page that does not say its squares hold signs", "inMorse: the squares hold dots and dashes, so the puzzle files `symbols: true`" in altered(page(symbols=False)),
     True)
same("a puzzle on Morse whose answers go in as words", bool(morse_entry.STATED.search("The title is to be read in Morse. Lights are entered normally.")), False)
same("a fill's step is found", genius_puzzles.steps_for("YAWS", "-.--.-.--...", puzzle_integrity.fill_ops(page(), "1-across"),
                                                         ops=puzzle_integrity.alteration_ops(page())), STEP)
plain = {k: v for k, v in page().items() if k != "inMorse"}
same("a page that files no Morse has no such step", "morse" in puzzle_integrity.fill_ops(plain, "1-across"), False)
same("the solver is told", ["ENTERED IN MORSE" in " ".join(solve_packet.figure_board_lines(p)) for p in (page(), plain)], [True, False])

sys.exit(1 if fails else 0)
