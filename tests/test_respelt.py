#!/usr/bin/env python3
# `respelt` (Listener 3429, "Phone Phreaks"): six-letter answers go in as the dictionary says them, and a stress mark or a
# hyphen has a square of its own. The checks, the filer and the page take the same characters; no other puzzle takes them.
#
#     python3 tests/test_respelt.py
import _path  # puts tools/ on sys.path
import json
import os
import subprocess
import sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import apply_solution
import hand_answers
import puzzle_integrity
import puzzle_schema
import source_rows
from _check import got_want_below as same, fails

WORDS = "six-letter solutions are entered as shown in the dictionary"
SAID = {"id": "x", "preamble": f"All {WORDS}.", "respelt": {"words": WORDS, "length": 6}}
PLAIN = {"id": "x", "preamble": SAID["preamble"]}

same("an answer is held with its marks, without accents, a schwa as E",
     [apply_solution.as_held(SAID, w) for w in ("MIS\u02c8HIT", "mis-set\u2019", "GR\u0100N", "WIT\u2019\u0259L", "PHONE ME!")],
     ["MIS'HIT", "MIS-SET'", "GRAN", "WIT'EL", "PHONEME"])
same("a plain puzzle's as before", apply_solution.as_held(PLAIN, "MIS'HIT"), "MISHIT")
same("a square holds a mark in such a puzzle only", [source_rows.is_grid_answer("MIS'HIT", p) for p in (SAID, PLAIN, {"symbols": True})],
     [True, False, False])
same("and no other mark", [source_rows.is_grid_answer(w, SAID) for w in ("A#B", "A1", "A&B", "A B")], [False] * 4)


def made(frm, entered, puzzle=SAID):
    return (apply_solution.altered(puzzle, "1-across", frm, entered)[0] or {}).get("steps")


same("an answer of the length is a respelling, whatever its letters", [made("MISHIT", "MIS'HIT"), made("WHEUGH", "HU")],
     [[{"op": "respelling"}]] * 2)
same("one of another length is not", made("WHEUGHS", "HOO"), None)
same("nor in a puzzle that does not say so", (made("WHEUGH", "HU", PLAIN), made("QUEUED", "KUD", PLAIN)), ([{"op": "deletion"}], None))


def light(solution, frm=None, op="respelling"):
    return {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": len(solution), "clue": {"text": "A clue"},
            "solution": solution, **({"alteration": {"from": frm, "steps": [{"op": op}]}} if frm else {})}


def flags(puzzle, *entries):
    out = []
    p = {**puzzle, "entries": list(entries)}
    puzzle_integrity.check_respelt(p, out)
    puzzle_integrity.check_alterations(p, out)
    return [why for _, _, why in out]


same("a sound puzzle", flags(SAID, light("MIS'HIT", "MISHIT"), light("-DOM")), [])
same("one still unsolved", flags(SAID, {**light("ABC"), "solution": None}), [])
same("words the preamble does not print", len(flags({**SAID, "respelt": {"words": "entered as it sounds"}}, light("HU", "WHEUGH"))), 1)
same("a stress mark in an answer entered as it is spelt", ["stress mark" in w for w in flags(SAID, light("HU", "WHEUGH"), {**light("O'ER"), "number": 2})], [True])
same("the step without the key", ["files no `respelt`" in w for w in flags(PLAIN, light("HU", "WHEUGH"))], [True])
same("an answer of another length", ["does not turn" in w for w in flags(SAID, light("HU", "WHEW"))], [True])
same("the key with no such answer", ["drop the key" in w for w in flags(SAID, light("HAT"))], [True])
for key in ("numeric", "digits", "symbols", "lettersAsNumbers", "alphabet"):
    same(f"never beside {key}", ["beside" in w for w in flags({**SAID, key: True}, {**light("ABC"), "solution": None})], [True])
same("the schema has the step", "respelling" in puzzle_schema.SCHEMA["$defs"]["alterationOp"]["enum"], True)

# Listener 2300: the printed grid's sounds, typed as they are drawn
GRANTED = {**SAID, "preambleGrants": [{"grants": ["fullSquares"], "words": WORDS}]}
same("a typed grid of sounds is read as its file holds them",
     hand_answers.typed_squares(GRANTED, {"grid": ["\u0259\u0101*\u2019", "\u0153b#?"], "multi": [[1, 3, "sh"]]}),
     ([["E", "A", "SH", "'"], ["OE", "B", "#", "?"]], None))
same("two letters in a square want the grant", hand_answers.typed_squares(SAID, {"grid": ["\u0153b"]})[0], None)
same("a figure is no sound", hand_answers.typed_squares(GRANTED, {"grid": ["a1"]}), (None, "row 1 column 2 is typed '1', no letter, stress mark or hyphen"))
same("a plain puzzle's grid is taken as typed", hand_answers.typed_squares(PLAIN, {"grid": ["\u0259"]}), (["\u018f"], None))

APP = """
import { S } from "./web/app/state.js";
import { squareChars, squareKey } from "./web/app/text.js";
import { slipNote } from "./web/app/entry.js";
const typed = (puzzle, keys) => { S.P = puzzle; return keys.map((k) => (squareKey(k) ? squareChars(k) : "")); };
const every = Array.from({ length: 0x2700 }, (_, i) => String.fromCharCode(i));
const said = { respelt: { words: "w" }, entries: [] };
console.log(JSON.stringify({ said: typed(said, ["'", "\\u2019", "-", "\\u016b", "\\u0259", "a", "1", "#", "Tab"]), plain: typed({}, ["'", "-", "\\u016b"]),
  every: typed(said, every), pasted: (S.P = said, squareChars("w\\u012bt\\u2019\\u0259l")), note: [said, { entries: [] }, ...["KOF", "MIS'HIT", undefined].map((solution) => ({ ...said, entries: [{ solution }] }))].map((p) => slipNote(p)) }));
"""
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True, text=True).stdout)
same("the page takes a typed mark, a curly one, and a letter without its accent", app["said"], ["'", "'", "-", "U", "E", "A", "", "", ""])
same("a plain puzzle takes none", app["plain"], ["", "", ""])
same("the page and the checks take the same characters", "".join(sorted(set("".join(app["every"])))),
     "".join(c for c in map(chr, range(0x2700)) if source_rows.is_grid_answer(c, SAID)))
same("a pasted word", app["pasted"], "WIT'EL")
same("the page says how to type them, here alone, and not where the answers held have none", ["apostrophe" in n for n in app["note"]], [True, False, False, True, True])

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
