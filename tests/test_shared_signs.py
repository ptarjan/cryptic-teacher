#!/usr/bin/env python3
# Signs whose name is split between the two answers that cross in their square (tools/shared_signs.py, Listener 3556): no
# preamble says so, so the whole solve has to prove it, and only where the preamble leaves how to enter answers to the solver.
#
#     python3 tests/test_shared_signs.py
import _path  # puts tools/ on sys.path
import copy
import json
import subprocess
import sys

import puzzle_integrity
import puzzle_schema
import shared_signs
import source_rows
from _check import got_want_below as same, fails

SAYS = "Clues are listed in alphabetical order. Solvers must deduce where and how to enter them."
#: across, the word it is made from, down, its word, and the place of the sign in each.
PAIRS = (("R*R", "RASTER", "F*Y", "FRISKY"), ("S^RE", "SCARRE", "F^ID", "FETID"), ("B:LAR", "BCOLLAR", "H:E", "HONE"),
         ("U~TING", "UTILTING", "X~AR", "XDEAR"))


def light(number, direction, x, y, solution, word):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(solution),
            "clue": {"text": "Some words"}, "solution": solution,
            **({"alteration": {"from": word, "steps": [{"op": "symbol"}]}} if word != solution else {})}


def puzzle(pairs=PAIRS, preamble=SAYS, **more):
    """The pairs one under another, each crossing in its sign."""
    entries = []
    for n, (across, word, down, other) in enumerate(pairs):
        at = next(i for i, c in enumerate(across) if not c.isalpha())
        up = next(i for i, c in enumerate(down) if not c.isalpha())
        entries += [light(2 * n + 1, "across", 0, 7 * n + up, across, word), light(2 * n + 2, "down", at, 7 * n, down, other)]
    return {"id": "listener-1", "preamble": preamble, "symbols": True, "sharedSigns": True,
            "dimensions": {"cols": 7, "rows": 7 * len(pairs)}, "entries": entries, **more}


def why(p):
    return " ".join(shared_signs.faults(p))


def flags(p):
    out = []
    puzzle_integrity.check_symbols(p, out)
    puzzle_integrity.check_alterations(p, out)
    return [w for _, _, w in out]


good = puzzle()
same("four signs, each shared by the two answers there", (shared_signs.faults(good), flags(good)), ([], []))
same("the part comes first or last in either answer", shared_signs.faults(puzzle((*PAIRS, ("LI=IN", "LIEIN", "S=ID", "SQUALID")))), [])
same("what the sign stands for", [shared_signs.piece(w, e) for e, w in (
    ("R*R", "RASTER"), ("F*Y", "FRISKY"), ("RR", "RASTER"), ("R*R", "RR"), ("R*S", "RASTER"), ("*A*", "ASTAR"))],
    ["ASTE", "RISK", None, None, None, None])
same("three prove nothing", "takes 4 to prove" in why(puzzle(PAIRS[:3])), True)
same("a preamble that says how answers go in", "does not leave it" in why(puzzle(preamble="Enter each answer in its light.")), True)
same("two parts that make no name of it", "together are no name of *" in why(puzzle((("R*T", "RASTAT", "F*Y", "FRISKY"), *PAIRS[1:]))), True)
same("a whole name in one answer is no share", "together are no name of :" in why(puzzle((*PAIRS[:2], ("B:B", "BCOLONB", "H:E", "HONE"), PAIRS[3]))), True)
same("one sign twice", "a sign of its own" in why(puzzle((*PAIRS, PAIRS[0]))), True)
same("another answer altered another way", "goes in plainly" in why(
    {**good, "entries": [*good["entries"], light(40, "down", 6, 20, "CAT", "CART")]}), True)
lone = copy.deepcopy(good)
lone["entries"].pop()
same("a sign nothing crosses", "in 1 answer(s)" in why(lone), True)
blank = copy.deepcopy(good)
blank["entries"][0]["solution"] = None
blank["entries"][0].pop("alteration")
same("an answer sent back is not judged, and the rest still stand", shared_signs.faults(blank), [])
same("without the flag each answer holds the whole name", len([w for w in flags({k: v for k, v in good.items() if k != "sharedSigns"})
                                                               if "does not turn" in w]), 8)
same("never without symbols", "goes with symbols" in " ".join(flags({k: v for k, v in good.items() if k != "symbols"})), True)
same("the schema has the key", [p for p in puzzle_schema.validate(puzzle_schema.order(good)) if "sharedSigns" in p], [])

# A fill's claim: some answer enters a sign for a part of its name.
bare = {**good, "entries": [{k: v for k, v in e.items() if k not in ("solution", "alteration")} for e in good["entries"]]}
ids = [f"{e['number']}-{e['direction']}" for e in good["entries"]]
fill = {i: e["solution"] for i, e in zip(ids, good["entries"])}
froms = {i: e["alteration"]["from"] for i, e in zip(ids, good["entries"])}
same("a fill that claims it is judged", shared_signs.faults(shared_signs.tried(bare, fill, froms)), [])
same("one of whole names makes no such claim", shared_signs.tried(bare, {"1-across": "R*R"}, {"1-across": "RASTERISKR"}), None)
same("nor any fill under another preamble", shared_signs.tried({**bare, "preamble": "Enter each answer."}, fill, froms), None)
for said, left in (("The correct letters should help the solver to determine how to enter the answers in the grid.", True),
                   ("Solvers must deduce the rule dictating how the answers are to be entered.", True),
                   ("Solvers must deduce the theme. Enter answers as they come.", False),
                   ("Solvers must deduce how the title was chosen.", False)):
    same(said, shared_signs.entering_left({"preamble": said}), left)

import solve_packet
same("the packet says how to give a sign, there alone", ["split between" in "\n".join(solve_packet.preamble_lines({"preamble": t, "entries": []}))
                                                         for t in (SAYS, "Enter each answer.")], [True, False])

APP = """
import { S } from "./web/app/state.js";
import { alphabetKeys, squareChars, squareKey } from "./web/app/text.js";
import { slipNote } from "./web/app/entry.js";
import { alterationWords, enteredHTML } from "./web/app/walkthrough.js";
S.P = { symbols: true, sharedSigns: true, entries: [] };
const said = (from, entered) => enteredHTML({ answer: from, entered, alteration: { from, steps: [{ op: "symbol" }] } }).replace(/<[^>]*>/g, "");
const out = { keys: alphabetKeys(), taken: [..."%s"].map((c) => squareKey(c) && squareChars(c) === c), said: [said("RASTER", "R*R"), said("SPICED", "SPI\\u00b8")],
  op: alterationWords("symbol"), note: slipNote(S.P) };
S.P = { symbols: true, entries: [] };
Object.assign(out, { plain: [alphabetKeys(), slipNote(S.P)], whole: said("REHASHED", "RE#ED") });
console.log(JSON.stringify(out));
""" % "".join(c for c in source_rows.SYMBOL_NAMES if c != "\\")
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True, text=True).stdout)
same("the squares take every sign", set(app["taken"]), {True})
same("each sign no keyboard has is a key", app["keys"], ["\u00b6", "\u00b8", "\u2021", "\u00f7"])
same("the hint says which letters the sign stands for", ["* stands for ASTE" in app["said"][0], "\u00b8 stands for CED" in app["said"][1]], [True, True])
same("and gives none of the answer that crosses", "RISK" in app["said"][0], False)
same("the step is worded, and the page says where the keys are", (app["op"], "under the grid" in app["note"]),
     ("a printed sign for part of its own name", True))
same("other puzzles with signs are as they were", (app["plain"], "stands for" in app["whole"]), ([[], ""], False))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
