#!/usr/bin/env python3
# `punctuationSquares` (Listener 2858, "All-Inclusive"): every space, apostrophe, hyphen and "!" of an answer takes a
# square, a space held as "_". The checks, the filer and the page take the same characters; no other puzzle takes them.
#
#     python3 tests/test_punctuation_squares.py
import _path  # puts tools/ on sys.path
import json
import os
import subprocess
import sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import apply_solution
import puzzle_integrity
import puzzle_schema
import source_rows
from _check import got_want_below as same, fails

MARKED = {"id": "x", "preamble": "Most answers can be entered normally.", "punctuationSquares": {"seen": "the printed solution"}}
PLAIN = {"id": "x", "preamble": MARKED["preamble"]}

same("an answer is held with its marks, a space as _, none trimmed",
     [apply_solution.as_held(MARKED, w) for w in ("JUDGES\u2019 RULES", " man", "roll ", "on!", "Tercel\u2013gentle", "JUDGES'_RULES", "Caf\u00e9.")],
     ["JUDGES'_RULES", "_MAN", "ROLL_", "ON!", "TERCEL-GENTLE", "JUDGES'_RULES", "CAFE"])
same("a plain puzzle's as before", apply_solution.as_held(PLAIN, "JUDGES' RULES"), "JUDGESRULES")
same("a square holds a mark in such a puzzle only", [source_rows.is_grid_answer("A_'!-", p) for p in (MARKED, PLAIN, {"symbols": True})],
     [True, False, False])
same("and no other mark, nor a bare space", [source_rows.is_grid_answer(w, MARKED) for w in ("A#B", "A1", "A&B", "A B", "A.")], [False] * 5)
same("its marks are not symbols for the filer to waive", apply_solution.crossed_characters(MARKED, {}), set())


def light(solution, number=1):
    return {"number": number, "direction": "across", "position": {"x": 0, "y": 0}, "length": len(solution or "abc"),
            "clue": {"text": "A clue"}, "solution": solution}


def flags(puzzle, *entries):
    out = []
    puzzle_integrity.check_punctuation_squares({**puzzle, "entries": list(entries)}, out)
    return [why for _, _, why in out]


same("a sound puzzle", flags(MARKED, light("UNI-"), light("MEDIA", 2)), [])
same("one still unsolved", flags(MARKED, light(None)), [])
same("the key with no mark in any square", ["drop the key" in w for w in flags(MARKED, light("MEDIA"))], [True])
same("a plain puzzle is not asked", flags(PLAIN, light("MEDIA")), [])
for key in ("numeric", "digits", "symbols", "lettersAsNumbers", "alphabet", "respelt"):
    same(f"never beside {key}", ["beside" in w for w in flags({**MARKED, key: True}, light("UNI-"))], [True])
same("the schema takes the key, and only with where it was seen",
     [bool(puzzle_schema.SCHEMA["properties"]["punctuationSquares"]["required"] == ["seen"])], [True])

APP = """
import { S } from "./web/app/state.js";
import { squareChars, squareKey, squareSign } from "./web/app/text.js";
const typed = (puzzle, keys) => { S.P = puzzle; return keys.map((k) => (squareKey(k) ? squareChars(k) : "")); };
const every = Array.from({ length: 0x2700 }, (_, i) => String.fromCharCode(i));
const marked = { punctuationSquares: { seen: "p" }, entries: [] };
console.log(JSON.stringify({ marked: typed(marked, [" ", "'", "\\u2019", "-", "!", "a", "1", "#", "Tab", "Enter"]), plain: typed({}, [" ", "'", "!"]),
  every: typed(marked, every), pasted: (S.P = marked, squareChars("judges\\u2019 rules")), sign: [squareSign("_"), (S.P = {}, squareSign("_"))] }));
"""
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True, text=True).stdout)
same("the page takes a typed space and mark", app["marked"], ["_", "'", "'", "-", "!", "A", "", "", "", ""])
same("a plain puzzle takes none", app["plain"], ["", "", ""])
same("the page and the checks take the same characters", "".join(sorted(set("".join(app["every"])))),
     "".join(sorted(set("ABCDEFGHIJKLMNOPQRSTUVWXYZ" + source_rows.PUNCTUATION_MARKS))))
same("a pasted answer", app["pasted"], "JUDGES'_RULES")
same("the space is drawn as a visible space there only", app["sign"], ["\u2423", "_"])

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
