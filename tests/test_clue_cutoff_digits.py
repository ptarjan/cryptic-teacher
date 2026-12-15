#!/usr/bin/env python3
# Does the burn's gate hold a clue that is a block of sudoku digits, in both states (digits, blank), and let a real
# clue with numbers in it through?
#
#     python3 tests/test_clue_cutoff_digits.py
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


def puzzle(pid, number, direction, text):
    return {"id": pid, "source": {"retrievedFrom": "newspaper"},
            "entries": [{"number": number, "direction": direction, "clue": {"text": text, "enumeration": "5"}}]}


DIGITS = "6 1 3 4 8 6 3 2 5 7 86 7 9 5 4 1 91 2 8 7 3 6 13 4 5 2 9 8"
check("digits flagged", bool(clue_cutoff.clue_why(DIGITS, "5")), True)
check("digits flagged, not OCR", bool(clue_cutoff.clue_why("9 5 3 2 47 8 5 37 8 4 1 49 5 6 8", "3", False)), True)
check("22147 passes", clue_cutoff.clue_why("Order flowers on island, first picked from 10 11 5 6 7 14 12 15 4", "6", True), None)
check("short numbers pass", clue_cutoff.clue_why("9 6 16", "5"), None)
check("cubes pass", clue_cutoff.clue_why("1, 8, 27, 64, 125, 216", "5"), None)
check("blank passes generally", clue_cutoff.clue_why("", "5"), None)
check("digits found in a puzzle", list(clue_cutoff.raw_suspects(puzzle("ftcryptic-99999", 4, "down", DIGITS))), ["4-down"])
# Its own rows: the live table empties as the real clues are filed.
clue_cutoff.HELD_BLANK = {"ftcryptic-99997": {"23-down"}, "ftcryptic-99998": {"25-down"}}
for pid, n in (("ftcryptic-99997", 23), ("ftcryptic-99998", 25)):
    eid = f"{n}-down"
    for state, text in (("digits", DIGITS), ("blank", ""), ("missing", None)):
        check(f"{pid} {state} held", list(clue_cutoff.raw_suspects(puzzle(pid, n, "down", text))), [eid])
    check(f"{pid} real text released", clue_cutoff.raw_suspects(puzzle(pid, n, "down", "Rank among Hindus, we hear")), {})
    check(f"{pid} other light blank passes", clue_cutoff.raw_suspects(puzzle(pid, 1, "across", "")), {})
check("other puzzle blank passes", clue_cutoff.raw_suspects(puzzle("ftcryptic-99999", 23, "down", "")), {})
sys.exit(1 if fails else 0)
