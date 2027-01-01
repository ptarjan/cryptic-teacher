#!/usr/bin/env python3
"""The printed solution of a page whose starred answers clump letters in one square (clumped_print): one letter a square in the diagram, and a
list of the answers with the letters each puts in the clump. A made-up board of three rows of hexagons."""
import copy
import json
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
import clumped_print
import open_grid
from _check import want_got_args as check, fails

CLUMP = "Two or more consecutive letters in the solutions to starred clues must temporarily be clumped into a single cell"
HEXES = (("E", "C", "F"), ("A", "TUS", "B"), ("G", "D", "H"))
LETTERS = {(x, y): part for y, row in enumerate(HEXES) for x, part in enumerate(row)}
NOTE = "Each TUS is a clump, as follows: S: 2 (A(TU)B, 3 C(US)D.\nThe winner is A. Solver."


def line(answer, label, text="Some words"):
    return {"label": label, "solution": answer, "clue": {"text": text, "enumeration": str(len(answer))}}


def page(listed, **more):
    return {"id": "listener-99999", "looseClues": True, "lightPaths": "line", "dimensions": {"cols": 3, "rows": 3}, "board": {"shape": "hex"},
            "preamble": CLUMP + ". Complete two unclued thematic entries.", "openGrid": {"way": "sixways", "partSquares": CLUMP},
            "preambleGrants": [{"grants": ["fullSquares"], "words": CLUMP}], "squareLabels": [["1", "3", ""], ["2", "", ""], ["4", "", ""]],
            "offGrid": [line("ATUB", "2", "*Some words"), line("CUSD", "3", "*Some words"), line("ECF", "1"), line("GDH", "4")],
            "uncluedPaths": [{"solution": "GSF", "path": "0,2 1,1 2,0"}, {"solution": "ASB", "path": "0,1 1,1 2,1"}],
            "fullSquares": [{"x": 1, "y": 1, "holds": "TUS"}], "solutions": {"origin": "published", "clumps": {"listed": listed, **more}}}


def faults(note=NOTE, **more):
    return len(open_grid.part_faults(page(clumped_print.listed(note), **more), LETTERS))


check("the list read off the note, a bracket too many and all", clumped_print.listed(NOTE), [["S", ["2 (A(TU)B", "3 C(US)D"]]])
check("a note with no list", clumped_print.listed("The winner is A. Solver, cells 5 and 40 (LOUSEWORT)."), [])
check("two readers alike give it", clumped_print.typed({"a": [{"note": NOTE}], "b": [{"note": NOTE}]}), clumped_print.listed(NOTE))
check("one alone does not", clumped_print.typed({"a": [{"note": NOTE}], "b": [{}]}), None)
check("nor two that differ", clumped_print.typed({"a": [{"note": NOTE}], "b": [{"note": NOTE.replace("(US)", "(UT)")}]}), None)

check("the right list stands", faults(), 0)
for name, was, now in (("a letter altered outside the brackets", "(TU)B", "(TU)D"), ("a letter altered inside", "(US)", "(UT)"),
                       ("the brackets moved", "A(TU)", "(AT)U"), ("another number", "3 C", "4 C"), ("an answer missing", ", 3 C(US)D", ""),
                       ("one listed twice", "3 C(US)D", "3 C(US)D, 3 C(US)D"), ("another letter of the diagram", "S: 2", "B: 2"),
                       ("no list at all", "S: ", "")):
    check(name, faults(NOTE.replace(was, now)) > 0, True)

SLIP = NOTE.replace("(US)D", "(USE)D")
check("a letter too many is refused", faults(SLIP) > 0, True)
check("unless it is named as the one misprint", faults(SLIP, misprint="3 C(USE)D"), 0)
check("a misprint the list does not have", faults(misprint="3 C(USE)D") > 0, True)
check("no misprint where the letters are a part of the clump", faults(misprint="3 C(US)D") > 0, True)
check("nor where another letter is altered too", faults(NOTE.replace("(US)D", "(UXE)D"), misprint="3 C(UXE)D") > 0, True)

SHOWN = open_grid.submitted(page([]), LETTERS)[0]
check("the print that is the submitted diagram gives the clump back", clumped_print.laid(page([]), SHOWN, SHOWN), (LETTERS, None))
for at in ((1, 1), (0, 0)):
    other = {**copy.deepcopy(SHOWN), at: "X"}
    check(f"another letter at {at}", clumped_print.laid(page([]), other, SHOWN)[0], None)
check("a square the print lacks", clumped_print.laid(page([]), {sq: ch for sq, ch in SHOWN.items() if sq != (2, 2)}, SHOWN)[0], None)

KEPT = json.loads((Path(__file__).resolve().parent.parent / "tools/data/puzzle.schema.json").read_text(encoding="utf-8"))["$defs"]["solutions"]["properties"]
check("the schema has the key the filer writes", set(KEPT[clumped_print.KEY]["properties"]), {"listed", "misprint"})
sys.exit(1 if fails else 0)
