#!/usr/bin/env python3
# Names entered as index marks, two numbered squares to a label (openGrid way `cited`, `labelled`, Listener 2100): the preamble gives the
# form, a right page passes, and each wrong copy is refused.
#
#     python3 tests/test_index_marks.py
import copy
import sys

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import apply_solution
import groups
import index_marks
import open_grid
import puzzle_integrity
import solve_packet

SAYS = "When solved, the puzzle explains in what form the names to which the clues lead are to be inserted into the diagram."
LINES = [("1, 2", "KERRY"), ("3, 4", "PEMBROKESHIRE"), ("5, 6", "LONDON"), ("7, 8", "HERTFORDSHIRE"), ("10, 9", "CAITHNESS")]
ROWS = ("INDEX", "MARKS")


def page(says=SAYS, lines=LINES, rows=ROWS, solved=True):
    at = {str(y * 5 + x + 1): (x, y) for y in range(2) for x in range(5)}
    p = {"id": "x-1", "preamble": says, "looseClues": True, "lightPaths": "line", "openGrid": {"ownNames": True},
         "squareLabels": [[""] * 5] * 2, "dimensions": {"cols": 5, "rows": 2},
         "marked": [{"x": x, "y": y, "text": n} for n, (x, y) in at.items()],
         "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 5, "clue": {"lines": []},
                      **({"solution": rows[y]} if solved else {})} for y in range(2)],
         "offGrid": []}
    for label, name in lines:
        item = {"label": label, "clue": {"text": "A place", "enumeration": str(len(name))}}
        if solved:
            two = [at[n] for n in label.split(", ")]
            item |= {"solution": "".join(rows[y][x] for x, y in two), "path": " ".join(f"{x},{y}" for x, y in two),
                     "alteration": {"from": name, "steps": [{"op": "indexMark"}]}}
        p["offGrid"].append(item)
    p = copy.deepcopy(p)
    index_marks.lay(p)
    return p


def altered(p):
    flags = []
    puzzle_integrity.check_alterations(p, flags)
    return [why for _, _, why in flags]


good = page()
check("the preamble gives the form", good["openGrid"] == {"way": "cited", "labelled": True}, good["openGrid"])
check("a right page passes", not open_grid.faults(good) and not altered(good), (open_grid.faults(good), altered(good)))
check("one not solved yet passes", not open_grid.faults(page(solved=False)), open_grid.faults(page(solved=False)))

plain = page(says="Solve the clues.")
check("without the words the form is not given", plain["openGrid"] == {"ownNames": True})
check("nor may it be filed", "`labelled` is of a preamble" in "".join(open_grid.faults({**plain, "openGrid": good["openGrid"]})))
check("with the words no other way may be", any("`labelled`" in why for why in open_grid.faults({**good, "openGrid": {"ownNames": True}})))

off = copy.deepcopy(good)
off["offGrid"][0]["label"] = "1, 11"
check("a label that names no square is refused", any("not the numbers of two squares" in why for why in open_grid.faults(off)))
short = copy.deepcopy(good)
short["offGrid"].pop()
check("a square that no label names is refused", any("do not name every square" in why for why in open_grid.faults(short)))
moved = copy.deepcopy(good)
moved["offGrid"][0]["path"] = "1,0 0,0"
check("letters not in the label's squares are refused", any("are not in the squares" in why for why in open_grid.faults(moved)))
bare = copy.deepcopy(good)
del bare["offGrid"][0]["alteration"]
check("a line that keeps no name is refused", any("step from the name" in why for why in open_grid.faults(bare)))
check("rows that do not say the form are refused", any("do not say in what form" in why for why in open_grid.faults(page(rows=("INDEX", "MARKT")))))
check("a place the mark is not of is refused",
      altered(page(lines=[("1, 2", "ESSEX"), *LINES[1:]])) == ["1-offgrid: step 1 'indexMark' does not turn ESSEX into IN"])

marks, names = {cid: item["solution"] for cid, item in groups.off_grid(good)}, dict(zip((f"{n}-offgrid" for n in range(1, 6)), (n for _, n in LINES)))
check("the count is of the name", not apply_solution.check_off_grid(good, marks, names), apply_solution.check_off_grid(good, marks, names))
check("a name of another length is refused", bool(apply_solution.check_off_grid(good, marks, {**names, "1-offgrid": "KERR"})))
check("and a mark with no name", bool(apply_solution.check_off_grid(good, marks, {})))

check("another page has no such step", "indexMark" not in puzzle_integrity.fill_ops(plain, "1-offgrid") and "indexMark" in puzzle_integrity.fill_ops(good, "1-offgrid"))
check("nor takes one filed", bool(altered({**good, "openGrid": {"ownNames": True}})))
check("the solver is told what a label is, and not what the form is", "two squares" in solve_packet.open_way(good) and "index" not in solve_packet.open_way(good).lower())
for mark, name in (("TW", "ESSEX"), ("VT", "STOKE"), ("VT", "STOKEONTRENT"), ("EX", "GREATYARMOUTH"), ("XE", "LONDON")):
    check(f"{mark} is of {name}", index_marks.enters(name, mark))

sys.exit(1 if fails else 0)
