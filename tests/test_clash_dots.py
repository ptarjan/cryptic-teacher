#!/usr/bin/env python3
"""A dot where an across and a down entry clash (tools/clash_dots.py, Listener 4071): it stands for a run of letters in each, and the
preamble's counts prove which entries have one. The clues' counts are then of cells, not letters (source_rows.CELLS_COUNTED)."""
import copy
import sys

import _path  # puts tools/ on sys.path
import clash_dots
import puzzle_integrity
import source_rows
from _check import got_want_below as same, fails

SAYS = ("Three dots must appear in the completed grid. Two of these result from clashing across and down entries. "
        "Numbers in brackets give the numbers of cells used for the grid entries.")
ROWS = ["CA.S", "XAEX", "XBN.", "T.PX"]


def line(label, solution, word, **more):
    return {**more, "label": label, "clue": {"text": "Some words", "enumeration": str(len(solution))}, "solution": solution,
            "alteration": {"from": word, "steps": [{"op": "symbol"}]}}


PAGE = {"id": "listener-99999", "preamble": SAYS, "symbols": True, "looseClues": True, "lightPaths": "line", "openGrid": {"way": "heading"},
        "dimensions": {"cols": 4, "rows": 4}, "squareLabels": [["1", "", "2", ""], ["", "4", "", ""], ["", "", "", ""], ["3", "", "", ""]],
        "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 4, "clue": {"lines": []}, "solution": row}
                    for y, row in enumerate(ROWS)],
        "offGrid": [line("1", "CA.S", "CAROLS", heading="Across"), line("3", "T.P", "TRAMP"), line("2", ".EN", "SEVEN", heading="Down"),
                    line("4", "AB.", "ABOUT")]}


def changed(edit):
    p = copy.deepcopy(PAGE)
    edit(p)
    return clash_dots.faults(p)


same("the counts are read", clash_dots.said(PAGE), (3, 2))
same("from an open grid only", clash_dots.said({"preamble": SAYS}), None)
same("such words let a square hold a dot", source_rows.symbols_stated({"preamble": SAYS}), True)
same("a dot printed in a square does not", source_rows.symbols_stated({"preamble": "The inserted letters are shown by dots in the grid."}), False)
same("the letters each dot stands for", clash_dots.runs(PAGE), {
    (2, 0): {"across": ("1", "ROL"), "down": ("2", "SEV")}, (1, 3): {"across": ("3", "RAM"), "down": ("4", "OUT")}})
same("a page that agrees", clash_dots.faults(PAGE), [])
same("a dot too few", changed(lambda p: p["entries"][2].update(solution="XBNX")), ["the grid holds 2 dots, and the preamble says 3"])
same("a word that is not entered plainly beside its dot", len(changed(lambda p: p["offGrid"][0]["alteration"].update({"from": "COROLS"}))), 1)
same("a clash of one line", changed(lambda p: p["offGrid"][3].update(solution="AB", alteration=None)),
     ["3: the dot at (1, 3) is on one line only, and a clash is of an across and a down one"])
same("an answer altered with no dot", len(changed(lambda p: p["offGrid"].append(line("4", "ABN", "ABOUT", heading="Across")))), 1)
same("as many clashes as it says", changed(lambda p: p.update(preamble=SAYS.replace("Two", "One"))),
     ["2 dots are on lines, and the preamble says 1 result from clashes"])
flags = []
puzzle_integrity.check_symbols({**PAGE, "preamble": SAYS.replace("Three", "Four")}, flags)
puzzle_integrity.check_alterations(PAGE, flags)
same("the write gate asks it", [why for _, _, why in flags], ["the grid holds 3 dots, and the preamble says 4"])
same("a dot is no run of letters on another page", puzzle_integrity.alteration_ops({"symbols": True})["symbol"]("CAROLS", "CA.S"), False)

# The counts of such a page are of cells.
same("a count of cells", [puzzle_integrity.line_miscount(PAGE, n, "CA.S", "CAROLS") for n in (4, 6)],
     [None, "CA.S takes 4 cells, and its clue counts 6, which the preamble says are cells"])
plain = {**PAGE, "preamble": "Answers are altered before entry."}
same("elsewhere a count is the answer's", [bool(puzzle_integrity.line_miscount(plain, n, "CA.S", "CAROLS")) for n in (4, 6)], [True, False])
# A page whose altered clues count an entry that skips letters of its answer (Listener 4230).
skips = {**PAGE, "preamble": "The other 2 appear in alphabetical order, with wordplay and length in brackets for the grid entry, which is the "
         "defined answer with one or two letters skipped."}
same("a count of the entry that skips letters", [puzzle_integrity.line_miscount(skips, *row) for row in (
    (4, "PATE", "PATTE"), (4, "PATE", "PLANTED"), (4, "PATE", "TAPES"), (5, "PATE", "PATTE"), (4, "PATE", None), (5, "PATE", None))], [
    None, "PATE is not PLANTED with one or two letters skipped, as the preamble says it is entered",
    "PATE is not TAPES with one or two letters skipped, as the preamble says it is entered",
    "PATE is 4 letters, and its clue counts 5, which the preamble says is the grid entry", None,
    "PATE is 4 letters, its clue counts 5: give the answer the clue counts as `from`, beside the letters entered"])
flags = []
puzzle_integrity.check_alterations({**skips, "offGrid": [line(str(k), "PATE", "PATTE", heading="Across") for k in range(3)]}, flags)
same("no more lines skip than it says", [why for _, _, why in flags if "skip letters" in why], ["3 lines skip letters, and the preamble says 2 do"])
same("other words for it", [source_rows.cells_counted({"preamble": t}) for t in (
    "The numbers in brackets refer to the lengths of grid entries.", "Numbers in brackets give the lengths of answers.")], [True, False])
same("the packet says how to give one", (len(clash_dots.told(PAGE)), clash_dots.told(plain)), (2, []))
sys.exit(1 if fails else 0)
