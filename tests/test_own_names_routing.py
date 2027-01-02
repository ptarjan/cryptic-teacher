"""The routing of a page whose clues name its squares (`own-names` in listener_open_eye.tsv), and what the pages beside it needed:
figures typed under the line, a settled name of two letters run together, labels that stand in from the edge, and a letter printed twice.
Made-up grids."""
import _path  # puts tools/ on sys.path

import sys

import file_typed_pages as typed
import lettered
import open_grid
import puzzle_integrity
from _check import detailed_below as check, fails

OWN, BARS = ("words of the page", "own-names"), ("words of the page", sorted(open_grid.PRINTED_BARS)[0])
LINES = [{"clue": {"text": "a + B = 7"}}]

check("the row's way says the clues name squares", typed.names_squares(OWN))
check("so do two numbers a light runs between (Listener 1101)", typed.names_squares(("words of the page", "chequers")))
check("another way, or no row, does not", not typed.names_squares(BARS) and not typed.names_squares(None))
check("lines that name squares, and no light's clue", typed.clues_name_squares(OWN, LINES, {}))
check("a page with no such line is not filed by them", not typed.clues_name_squares(OWN, [], {}))
check("nor one with a light's clue", not typed.clues_name_squares(OWN, LINES, {"1-across": {"text": "a"}}))
check("nor one whose row says another way", not typed.clues_name_squares(BARS, LINES, {}))
check("bars typed beside clues that name squares are printed", typed.bars_printed("own-names", True, False))
check("unless the page says they are the solver's", not typed.bars_printed("own-names", True, True))
check("a way that prints bars keeps them", typed.bars_printed(BARS[1], False, True))
check("own-names alone, its clues naming no square, prints none", not typed.bars_printed("own-names", False, False))
check("the blank diagram of a map's sheets stands as typed", typed.bars_printed("cited sheets=U:0,0,3,4,73;Q:3,0,10,4,03", False, False))
check("that of a cited page with no sheets does not", not typed.bars_printed("cited", False, False))

check("a figure under the line is the same figure", typed.squashed("F₁ (n)") == typed.squashed("F1 (n)"))
check("but not another one", typed.squashed("F₁ (n)") != typed.squashed("F2 (n)"))
check("the typing that shows it under the line is kept", typed.lowered_as_typed("Let F1 (n), 21.", ["Let F₁(n), 21"]) == "Let F₁ (n), 21.")
check("one with other words is not", typed.lowered_as_typed("Let F1 (n)", ["Set F₁(n)"]) == "Let F1 (n)")

SUMS = "An example is (1, 2), (3) where { 1 + 2 = 3 and 1 x 2 x 3 = 6, all told."
check("a bracket beside joined lines is the page's where two typings have it", not typed.unread(SUMS, [SUMS, SUMS]))
check("but not on one reader's word", typed.unread(SUMS) and typed.unread(SUMS, [SUMS]))
check("nor where the other has none", typed.unread(SUMS, [SUMS, SUMS.replace("{ ", "")]))
check("nor one that opens a reader's own mark", typed.unread("set {? out", ["set {? out"] * 2))


def deep(**top):
    """label_depths of a grid whose first column and last have two holes above them."""
    return puzzle_integrity.label_depths({"dimensions": {"rows": 3, "cols": 3}, "blank": ["o.o", "o.o", "..."], "edgeLabels": {"top": top}}, "top")


check("labels stand on the edge", deep(labels=["X", "I", "XI"]) == [0, 0, 0])
check("or at the first square under the holes", deep(labels=["X", "I", "XI"], atSquares=True) == [2, 0, 2])


def repeats(said, rows=(5, 5), solutions=("35", "35")):
    """repeat_faults of two lights d going across, one in the first row and one in the second."""
    puzzle = {"squareLabels": [["d", "", "", "", ""], ["d", "", "", "", ""]], "repeatedLetters": said,
              "entries": [{"label": "d", "direction": "across", "solution": s} for s in solutions]}
    return lettered.repeat_faults(puzzle, ["d"], [("across", [(y, x) for x in range(size)]) for y, size in enumerate(rows)])


check("a letter in two squares is refused", any("in two squares" in why for why in repeats([])))
check("unless the page is seen to print it so", repeats(["d"]) == [], repeats(["d"]))
check("its lights are of one length", any("not alike" in why for why in repeats(["d"], rows=(5, 4))))
check("and of one solution", any("different solutions" in why for why in repeats(["d"], solutions=("35", "36"))))
check("a letter printed once is no repeat", any("not print twice" in why for why in repeats(["d", "e"])))

sys.exit(1 if fails else 0)
