#!/usr/bin/env python3
"""Lines that drift below a printed line (open_grid.drift_faults, Listener 3418), and starred ones clumped in a hexagon
(open_grid.clump_faults, Listener 3527): the right fill stands and a wrong one is refused."""
import copy
import sys

import _path  # puts tools/ on sys.path
import open_grid
from _check import got_want_below as same, fails


def page(rows, **more):
    """A page of these rows, each a list of what its squares hold."""
    size = {"cols": len(rows[0]), "rows": len(rows)}
    return {"id": "listener-99999", "looseClues": True, "lightPaths": "line", "dimensions": size, "squareLabels": [[""] * size["cols"] for _ in rows], **more}


def letters(rows):
    return {(x, y): part for y, row in enumerate(rows) for x, part in enumerate(row)}


def line(answer, label="", text="Some words"):
    return {"label": label, "solution": answer, "clue": {"text": text, "enumeration": str(len(answer))}}


WORDS = "Below the line, answers reading across may drift gently up and down"
SAYS = (WORDS + ". The overall arrangement of answers is symmetrical about a central vertical axis. Clues are given in normal order of appearance "
        "of the answers' starting points. Solvers should shade the unclued answer.")
ROWS = ("STONE", "LEAVE", "HLUNE", "POAST")
DRIFT = page(ROWS, preamble=SAYS, openGrid={"way": "plain", "drift": {"words": WORDS, "after": 2}}, bars=[".....", "bbbbb", ".....", "....."],
             uncluedPaths=[{"solution": "PLUST", "path": "0,3 1,2 2,2 3,3 4,3"}])
ACROSS, DOWN = ("STONE", "LEAVE", "HOUSE", "PLANT"), ("SLHP", "EEET")


def drift(rows=ROWS, across=ACROSS, down=DOWN, **more):
    lines = [(line(a), "across") for a in across] + [(line(a), "down") for a in down]
    return [why.removeprefix("openGrid: ") for why in open_grid.drift_faults({**DRIFT, **more}, letters(rows), lines)]


same("the right fill, two lines drifting and two over the line", drift(), [])
same("a wrong letter", drift(rows=("STONE", "LEAVE", "HLUNE", "POAKT")), ["line 3: HOUSE does not read across in the grid"])
same("a drift of two rows", open_grid.drift_runs(letters(("AAA", "BXX", "XXX", "XCX")), "BC", "across", 1), [])
same("a drift above the line", drift(across=("SEONE", *ACROSS[1:])), ["line 1: SEONE does not read across in the grid"])
same("a line across goes over the line", drift(across=("STONE", "LLUNE", *ACROSS[2:])), ["line 2: LLUNE does not read across in the grid"])
same("lines out of the order of their starts", drift(across=("STONE", "LEAVE", "PLANT", "HOUSE")),
     ["line 4: HOUSE starts before the across line above it in the list, and the clues are in the order of their starts"])
same("a line with nothing opposite it", drift(down=("SLHP",)), ["line 5: SLHP has no answer opposite it, and the arrangement is symmetrical"])
same("a preamble that says neither", drift(across=("STONE", "LEAVE", "PLANT", "HOUSE"), down=("SLHP",), preamble=WORDS, uncluedPaths=[]), [])
same("squares no line runs through", any("no line runs through" in why for why in drift(across=ACROSS[:3])), True)
same("the shaded answer left out, one a clue has, and one that does not read", [len(drift(uncluedPaths=given)) for given in (
    [], [{"solution": "HOUSE", "path": "0,2 1,3 2,2 3,3 4,2"}], [{"solution": "PLUST", "path": "0,3 1,2 2,3 3,3 4,3"}])], [1, 1, 1])
same("an unfinished solve is not held to the whole", open_grid.drift_faults(DRIFT, letters(ROWS), [(line("HOUSE"), "across"), ({"label": ""}, "down")]), [])
same("the page as printed", [bool(open_grid.drift_page_faults({**DRIFT, **more})) for more in (
    {}, {"preamble": "Answers may drift."}, {"bars": ["....."] * 4}, {"openGrid": {"way": "plain", "drift": {"words": WORDS, "after": 3}}},
    {"openGrid": {"way": "either", "drift": {"words": WORDS, "after": 2}}})], [False, True, True, True, True])

CLUMP = "Two or more consecutive letters in the solutions to starred clues must temporarily be clumped into a single cell"
HEXES = (("E", "C", "F"), ("A", "TUS", "B"), ("G", "D", "H"))
STARRED = [line("ATUB", "2", "*Some words"), line("CUSD", "3", "*Some words"), line("ECF", "1"), line("GDH", "4")]
BARE = [{"solution": "GSF", "path": "0,2 1,1 2,0"}, {"solution": "ASB", "path": "0,1 1,1 2,1"}]
BOARD = page(HEXES, preamble=CLUMP + ". Complete two unclued thematic entries.", openGrid={"way": "sixways", "partSquares": CLUMP}, preambleGrants=[{"grants": ["fullSquares"], "words": CLUMP}], board={"shape": "hex"},
             squareLabels=[["1", "3", ""], ["2", "", ""], ["4", "", ""]], offGrid=STARRED, uncluedPaths=BARE)


def clump(rows=HEXES, lines=STARRED, **more):
    return [why.removeprefix("openGrid: ") for why in open_grid.part_faults({**copy.deepcopy(BOARD), "offGrid": lines, **more}, letters(rows))]


same("the clumped page, and its entries counted", [open_grid.clumps(BOARD), open_grid.unclued_said(BOARD)], [True, 2])
same("the right fill", clump(), [])
same("its submitted diagram", open_grid.submitted(BOARD, letters(HEXES))[0][1, 1], "S")
same("a wrong letter in a hexagon", bool(clump(rows=(HEXES[0], ("A", "TUX", "B"), HEXES[2]))), True)
same("a letter of the clump that no line takes", bool(clump(rows=(HEXES[0], ("A", "TUSS", "B"), HEXES[2]))), True)
same("an unstarred line through a clump", bool(clump(lines=[line("ATUB", "2"), *STARRED[1:]])), True)
same("a starred line of one letter there", bool(clump(lines=[line("ATB", "2", "*Some words"), *STARRED[1:]])), True)
same("a starred line that misses it", bool(clump(lines=[*STARRED[:3], line("GDH", "4", "*Some words")])), True)
same("entries that differ, one missing, one bent, and two of the same squares", [bool(clump(uncluedPaths=given)) for given in (
    [BARE[0], {"solution": "ATB", "path": "0,1 1,1 2,1"}], BARE[:1], [BARE[0], {"solution": "ASH", "path": "0,1 1,1 2,2"}],
    [BARE[0], {"solution": "FSG", "path": "2,0 1,1 0,2"}])], [True] * 4)
same("no entry through the clump", bool(clump(uncluedPaths=[{"solution": "ECF", "path": "0,0 1,0 2,0"}, {"solution": "GDH", "path": "0,2 1,2 2,2"}])), True)
sys.exit(1 if fails else 0)
