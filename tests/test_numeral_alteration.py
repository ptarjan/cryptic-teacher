#!/usr/bin/env python3
# Roman numerals entered as figures (Listener 1313): the preamble's words state digits and the `numeral`
# alteration step, the step verifies each figure, and it stands nowhere the preamble does not say so.
#
#     python3 tests/test_numeral_alteration.py
import copy
import sys
from pathlib import Path

import _path  # noqa: F401  (puts tools/ on sys.path)
import fetch_puzzle
import genius_puzzles
import puzzle_integrity as pi

fails = 0


def same(what, got, want):
    global fails
    if got == want:
        print(f"  ok: {what}")
    else:
        print(f"  FAIL: {what}\n    want {want}\n    got  {got}")
        fails += 1


PRE = ("Before insertion in the diagram, figures must be substituted for any of the following Roman numerals "
       "(whether singly or in groups): I, V, X, L, C, D, M.")
op = pi.ALTERATION_OPS["numeral"]

same("its words state digits", fetch_puzzle.digits_stated({"preamble": PRE}), True)
same("and the numeral step", pi.states_numerals({"preamble": PRE}), True)
for text in ("The theme is historical figures.", "Figures must be read backwards.",
             "Roman numerals appear in some clues."):
    same(f"{text!r} states no numeral step", pi.states_numerals({"preamble": text}), False)

for word, entry in (("IXION", "910N"), ("SILICIOUS", "S15011010US"), ("MIX", "100110"), ("OD", "0500"),
                    ("SMILING", "S10001501NG"), ("ALIVE", "A54E"), ("ALIVE", "A504E"), ("ALIVE", "A515E"),
                    ("ALIVE", "A5015E")):
    same(f"{word} is entered {entry}", op(word, entry), True)
for word, entry, why in (("IXION", "911N", "a wrong value"), ("MIX", "1001", "a numeral left out"),
                         ("IXION", "91ON", "O left a letter"), ("IXION", "1100N", "no split of the run gives it"),
                         ("IL", "49", "IL is no Roman numeral"), ("PIN", "PIN", "nothing altered"),
                         ("PIN", "P2N", "I is not 2"), ("NAVY", "NA6Y", "V is not 6"),
                         ("ALIVE", "A54F", "another letter changed")):
    same(f"{word} as {entry} is refused: {why}", op(word, entry), False)


def flags(preamble, frm, entry, digits=True):
    p = {"id": "x-1", "preamble": preamble, "entries": [
        {"number": 1, "direction": "across", "length": len(entry), "solution": entry,
         "alteration": {"from": frm, "steps": [{"op": "numeral"}]}, "clue": {"text": "Clue"}}]}
    if digits:
        p["digits"] = True
    out = []
    pi.check_alterations(p, out)
    return [f[0] for f in out]


same("the step stands under the preamble", flags(PRE, "IXION", "910N"), [])
same("a wrong figure is flagged", flags(PRE, "IXION", "990N"), ["ALTERED"])
same("so is one with digits not waived", flags(PRE, "IXION", "910N", digits=False), ["ALTERED"])
same("and the step under another preamble", flags("Squares contain digits.", "IXION", "910N"), ["ALTERED"])
same("a fill reads TOO as T00 by the numeral step, not a substitution",
     genius_puzzles.steps_for("TOO", "T00", pi.fill_ops({"preamble": PRE})), [{"op": "numeral"}])
same("a fill of another puzzle is offered no numeral step",
     "numeral" in pi.fill_ops({"preamble": "Answers are reversed."}), False)

held = fetch_puzzle.read_puzzle_file(Path(__file__).resolve().parent.parent
                                     / "puzzles/listener/1955/listener-1313.json")
for name, check in (("alterations", pi.check_alterations), ("digits", pi.check_digits)):
    out = []
    check(held, out)
    same(f"listener-1313 passes the {name} check", out, [])
cells = {(e["position"]["x"] + i * (e["direction"] == "across"),
          e["position"]["y"] + i * (e["direction"] == "down")): c
         for e in held["entries"] for i, c in enumerate(e["solution"])}
same("its digits total 112, as its preamble says", sum(int(c) for c in cells.values() if c.isdigit()), 112)
spoilt = copy.deepcopy(held)
next(e for e in spoilt["entries"] if "alteration" in e)["alteration"]["from"] += "I"
out = []
pi.check_alterations(spoilt, out)
same("and a word its entry does not spell is flagged", [f[0] for f in out], ["ALTERED"])

if fails:
    print(f"{fails} failed")
    sys.exit(1)
print("all passed")
