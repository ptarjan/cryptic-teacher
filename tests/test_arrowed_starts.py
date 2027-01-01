#!/usr/bin/env python3
"""An open grid whose answers begin at its arrows, each less one letter (`openGrid.arrowed`), on Listener 3647: the letters lost end the
quotation that the squares under the dashed outline begin, and one change breaks each check."""
import copy
import json
import sys

import _path  # puts tools/ on sys.path
import arrowed_starts
import full_squares
import open_grid
import puzzle_paths
import source_rows
from _check import fails
from _check import want_got_args as check
from groups import off_grid

PAGE = json.loads(puzzle_paths.find("listener-3647").read_text(encoding="utf-8"))
LETTERS = arrowed_starts.grid_letters(PAGE, full_squares.parts)
LINES = dict(off_grid(PAGE))
TOLD = {cid: item["alteration"]["from"] for cid, item in LINES.items()}
QUOTATION = PAGE["openGrid"]["arrowed"]
FIRST = next(iter(TOLD))


def one(what, want, change):
    puzzle = copy.deepcopy(PAGE)
    change(puzzle)
    check(what, True, any(want in why for why in open_grid.faults(puzzle)))


def refused(what, want, puzzle=PAGE, letters=None, answers=None, quotation=QUOTATION):
    laid, why = arrowed_starts.lay(puzzle, letters or LETTERS, answers or TOLD, quotation)
    check(what, (None, True), (laid, want in (why or "")))


def without(line):
    """The page less the first of its drawn lines that `line` is true of."""
    puzzle = copy.deepcopy(PAGE)
    puzzle["drawn"].remove(next(drawn for drawn in puzzle["drawn"] if line(drawn)))
    return puzzle


check("the page's answers follow the rule", [], open_grid.faults(PAGE))
laid, why = arrowed_starts.lay(PAGE, LETTERS, TOLD, QUOTATION)
check("the filer lays them as they are filed", ({cid: item["solution"] for cid, item in LINES.items()}, None),
      ({cid: entered for cid, (entered, _) in (laid or {}).items()}, why))

one("a line that enters other letters", "is not what goes in", lambda p: p["offGrid"][0].update(solution="NIGHTAP"))
one("an answer that loses no letter of the quotation", "that it loses", lambda p: p["offGrid"][0]["alteration"].update({"from": "MADHOUSE"}))
one("a quotation that is not the grid's", "do not begin the quotation", lambda p: p["openGrid"].update(arrowed=QUOTATION.replace("BEING", "BEGIN")))
one("a preamble that says nothing of it", "whose preamble says", lambda p: p.update(preamble="Answers are entered in the grid."))
one("another way of entry", "takes no other key", lambda p: p["openGrid"].update(handed=True))
one("a line with no whole answer", "written with every answer", lambda p: p["offGrid"][0].pop("alteration"))
one("the page's own star not listed as empty", "not those whose star the page prints", lambda p: p["fullSquares"].pop(0))

refused("an altered answer", "does not read from its arrow", answers={**TOLD, FIRST: "NIGHTCAB"})
refused("an answer of another count", "its clue says", answers={**TOLD, FIRST: "NIGHTCAPS"})
refused("an answer left out", "not an answer for each clue", answers={cid: word for cid, word in TOLD.items() if cid != FIRST})
refused("two clues' letters of the quotation exchanged", "the letter of the quotation", quotation=QUOTATION.replace("TO GET INSULTED IN", "OT GET INSULTED IN"))
refused("an altered letter of the grid", "does not read from its arrow", letters={**LETTERS, (0, 0): "M"})
refused("an altered letter under the outline", "do not begin the quotation", letters={**LETTERS, arrowed_starts.outline(PAGE)[0]: "Q"})
refused("a letter where a star is", "squares hold a star", letters={**LETTERS, (7, 14): "S"})
refused("a page with an arrow less", "arrows", puzzle=without(lambda line: line.get("arrow")))
refused("a page with no outline", "do not begin the quotation", puzzle=without(lambda line: line.get("dashed")))

ROWS = [["*" if (x, y) in arrowed_starts.given(PAGE) or LETTERS.get((x, y)) == "STAR" else LETTERS[x, y] for x in range(15)] for y in range(15)]
rows, why = arrowed_starts.typed(PAGE, ROWS, [])
check("the readers' stars are STAR, and the page's own is no letter", (None, "#", ["STAR"] * 3),
      (why, rows[0][7], [rows[7][0], rows[7][14], rows[14][7]]))
check("a star too few is refused", None, arrowed_starts.typed(PAGE, [*ROWS[:14], ["A"] * 15], [])[0])
check("and so is a grid with the page's own star typed as a letter", None, arrowed_starts.typed(PAGE, [["A"] * 15, *ROWS[1:]], [])[0])

OTHER = {**PAGE, "preamble": "Answers are entered in the grid."}
check("only a page that says it all waives its lines' counts", (True, False),
      tuple(bool(source_rows.count_waived(p, FIRST, [8], 7)) for p in (PAGE, OTHER)))
check("and only there is a printed star no letter", (1, 0), (len(arrowed_starts.given(PAGE)), len(arrowed_starts.given(OTHER))))

sys.exit(1 if fails else 0)
