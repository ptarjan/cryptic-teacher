#!/usr/bin/env python3
"""A grid whose crossing answers clash by design, their squares taking the difference of the letters' numbers, two digits or a shape
(Listener 4028). The card and most of its words are made up."""
import json
import os
import subprocess
from pathlib import Path

import _path  # puts tools/ on sys.path
import apply_solution
import clash_numbers
import full_squares
import puzzle_integrity
import solve_packet
from _check import want_got_args as check, fails

os.chdir(Path(__file__).resolve().parent.parent)
SAID = ("Solvers must enter single digits in a region of 4 cells, using A=1, B=2, . . . , Z=26; where letters from crossing answers conflict, enter "
        "the difference. In one additional cell a two-digit number is required which exceeds the letter-value or difference by a multiple of 26. "
        "In one special cell the same appropriate outline shape is indicated as the entry; for each clue affecting it, the number in parentheses "
        "does not match the answer's length.")
O = clash_numbers.SHAPE


def light(eid, x, y, length):
    n, way = eid.split("-")
    return {"number": int(n), "direction": way, "position": {"x": x, "y": y}, "length": length, "clue": {"text": "A clue", "enumeration": str(length)}}


#  S T A B L E      MOTIVE crosses F K A U F: 15-6, 20-11, 9-1, 22-21, and 6-5 with 26 more, the sum of the four
#  M 9 9 8 1 27     SLENDER crosses TFHO: LE and HO are the hole
#  S o N D E R
GRANTS = [{"grants": ["lettersAsDigits"], "words": "Solvers must enter single digits in a region of 4 cells"},
          {"grants": ["fullSquares"], "words": "In one additional cell a two-digit number is required", "count": 1}]
P = {"id": "made-1", "preamble": SAID, "preambleGrants": GRANTS, "digits": True, "symbols": True, "fullSquares": [],
     "dimensions": {"cols": 6, "rows": 3}, "entries": [
         light("1-across", 0, 0, 6), light("6-across", 0, 1, 6), light("7-across", 0, 2, 6),
         *(light(f"{x + 1}-down", x, 0, 3) for x in range(1, 6))]}
FILL = {"1-across": ("STABLE", None), "6-across": ("M/9/9/8/1/27", "MOTIVE"), "7-across": (f"S{O}NDER", "SLENDER"), "2-down": (f"T9{O}", "TFHO"),
        "3-down": ("A9N", "AKN"), "4-down": ("B8D", "BAD"), "5-down": ("L1E", "LUE"), "6-down": ("E/27/R", "EFR")}


def held(fill):
    return {e: v.split("/") if "/" in v else list(v) for e, (v, _) in fill.items()}


def judged(**changed):
    fill = {**FILL, **{f"{k.strip('_').replace('_', '-')}": v for k, v in changed.items()}}
    return clash_numbers.faults(P, held(fill), {e: w for e, (_, w) in fill.items() if w})


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in why for why in got) or got)


check("the counts are the preamble's", {"region": 4, "double": 1, "shape": 1}, clash_numbers.stated(P))
check("a preamble whose clashes are resolved otherwise has none", None, clash_numbers.stated({"preamble": "Clashes in the grid must be resolved."}))
check("the card adds up", [], judged())
refused("a wrong answer under a number", judged(_4_down=("B8D", "BED")), "4-down: I and E at (3, 1) come to 4, not 8")
refused("a clash outside the numbers", judged(_5_down=("O1E", "OUE")), "crossing letters disagree at (4, 0)")
refused("a letter where the preamble has a number", judged(_6_across=("M/9/9/I/1/27", "MOTIVE"), _4_down=("BID", None)), "3 squares hold one digit, and the preamble says 4")
refused("two digits that are no multiple of 26 more", judged(_6_across=("M/9/9/8/1/28", "MOTIVE"), _6_down=("E/28/R", "EFR")), "come to 1, not 28")
refused("another multiple of 26", judged(_6_across=("M/9/9/8/1/53", "MOTIVE"), _6_down=("E/53/R", "EFR")), "53 at (5, 1) is not the sum of the digits in line with it, 27")
refused("a shape that the two answers do not name", judged(_2_down=(f"T9{O}", "TFCH")), "LE and CH at (1, 2) are no name of the shape")
refused("letters that are not the answer's", judged(_7_across=(f"S{O}NDER", "BLENDER")), "is not BLENDER with a letter, its number or a shape")

for before, after, ok in (("HUDSON", "7547964", True), ("HUDSON", "75479", False), ("SLENDER", f"S{O}NDER", True), ("SLENDER", f"S{O}N{O}R", False),
                          ("PIOLET", f"55O{O}T", True), ("STABLE", "STABLE", False)):
    check(f"{before} entered as {after}", ok, clash_numbers.enters(before, after))

squares, why = full_squares.worked_out(P, held(FILL), wholes={e: w for e, (_, w) in FILL.items() if w})
check("the fill files its square of two digits", ([{"x": 5, "y": 1, "holds": "27"}], None), (squares, why))
raw = {e: {"answer": v, **({"from": w} if w else {})} for e, (v, w) in FILL.items()}
made, why = apply_solution.fill_alterations(P, raw, {e: v for e, (v, _) in FILL.items()}, {e: w for e, (_, w) in FILL.items() if w})
check("and one step from each altered answer", ([], {"letterValue"}, 7), (why, {s["op"] for a in made.values() for s in a["steps"]}, len(made)))

filed = {**P, "fullSquares": squares, "entries": [
    {**e, "solution": "".join(held(FILL)[eid]), **({"split": FILL[eid][0]} if "/" in FILL[eid][0] else {}), **({"alteration": made[eid]} if eid in made else {})}
    for e in P["entries"] for eid in [f"{e['number']}-{e['direction']}"]]}
flags = []
puzzle_integrity.check_alterations(filed, flags)
puzzle_integrity.check_symbols(filed, flags)
puzzle_integrity.check_digits(filed, flags)
check("the filed card passes", [], flags + full_squares.problems(filed))
filed["entries"][5]["alteration"]["from"] = "BED"
puzzle_integrity.check_symbols(filed, flags)
check("and one with a wrong answer is flagged", True, any("come to 4, not 8" in why for *_, why in flags) or flags)
check("the solver is told, there alone", (True, []), ("a number in 4 squares" in " ".join(clash_numbers.told(P)), clash_numbers.told({"preamble": "Enter each answer."})))
check("and in the packet", True, "How to give such answers" in " ".join(solve_packet.preamble_lines(P)))

APP = """
import { S } from "./web/app/state.js";
import { alphabetKeys, squareChars, squareKey } from "./web/app/text.js";
import { alterationWords } from "./web/app/walkthrough.js";
const out = [];
for (const preamble of [%s, "Enter each answer."]) {
  S.P = { digits: true, symbols: true, entries: [], preamble };
  out.push([alphabetKeys(), squareKey("\\u25cb"), squareChars("5\\u25cb"), alterationWords("letterValue")]);
}
console.log(JSON.stringify(out));
""" % json.dumps(SAID)
card, other = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True, text=True).stdout)
check("the page has a key for the shape, and its squares take it", [[O], True, "5" + O], card[:3])
check("the step is worded for it", True, "a number or a shape" in card[3])
check("another puzzle has neither", ([], "each letter written as its digit"), (other[0], other[3]))

if fails:
    raise SystemExit(len(fails))
print("all clash-number checks passed")
