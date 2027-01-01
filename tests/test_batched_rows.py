#!/usr/bin/env python3
# A magic square whose clues come in batches, a row each (openGrid way `batches`, Listener 1219): the preamble gives the form, a right
# page passes, and each wrong copy is refused.
#
#     python3 tests/test_batched_rows.py
import copy
import sys

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import batched_rows
import hand_answers
import open_grid
import solve_packet
import square_values

ROWS = [[29, 27, 13, 11, 3, 28], [30, 36, 15, 5, 18, 7], [25, 17, 6, 16, 35, 12],
        [14, 2, 21, 31, 20, 23], [4, 19, 32, 22, 1, 33], [9, 10, 24, 26, 34, 8]]
GIVEN = {(4, 0), (0, 1), (1, 2), (3, 3), (2, 4), (5, 5)}
SAYS = ("The given square, when correctly supplied with the numbers 1 to 36, some of which are already in place, is a magic one. "
        "Clues are given in batches for each of the rows A, B, C, D, E, F.")


def page(rows=ROWS, solved=True):
    off, n = [], 0
    for y, row in enumerate(ROWS):
        for i, v in enumerate(sorted(v for x, v in enumerate(row) if (x, y) not in GIVEN)):
            n += 1
            off.append({**({"heading": f"Row {'ABCDEF'[y]}"} if not i else {}), "clue": {"text": f"clue {n}"}, "solution": str(v) if solved else None})
    return {"id": "batch-1", "preamble": SAYS, "dimensions": {"cols": 6, "rows": 6}, "openGrid": {},
            "lightPaths": "line", "looseClues": True, "squareLabels": [[""] * 6 for _ in range(6)],
            "marked": [{"x": x, "y": y, "text": str(ROWS[y][x])} for x, y in sorted(GIVEN)], "offGrid": off,
            "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 6, "clue": {"lines": []},
                         "solution": "".join(map(str, row)) if solved else None, **({"split": "/".join(map(str, row))} if solved else {})}
                        for y, row in enumerate(rows)]}


def laid(**kw):
    p = page(**kw)
    batched_rows.lay(p)
    return p


def wrong(name, words, change, **kw):
    p = laid(**kw)
    change(p)
    got = batched_rows.faults(p)
    check(name, any(words in f for f in got), got)


good = laid()
check("the preamble gives the form", (good["openGrid"], good["squaresHold"], good["numeric"]) == ({"way": "batches"}, "1 to 36", True))
check("a right page passes", not batched_rows.faults(good), batched_rows.faults(good))
check("and by the open grid's own check", not open_grid.faults(good), open_grid.faults(good))
check("one not solved yet passes", not batched_rows.faults(laid(solved=False)))
for name, says in (("no batches said", SAYS.split(". ")[0] + "."), ("no magic square said", SAYS.split(". ")[1]),
                   ("another count of numbers", SAYS.replace("1 to 36", "1 to 25")), ("five rows named", SAYS.replace(", F", ""))):
    p = {**page(), "preamble": says}
    batched_rows.lay(p)
    check(f"{name}: no form", p["openGrid"] == {} and "squaresHold" not in p)
    check(f"{name}: the way is refused", "the preamble does not say" in batched_rows.faults({**good, "preamble": says})[0])

swapped = copy.deepcopy(ROWS)
swapped[0][0], swapped[0][1] = swapped[0][1], swapped[0][0]
check("two numbers of a row changed about break the sums", any("the grid" in f for f in batched_rows.faults(laid(rows=swapped))))
twice = copy.deepcopy(ROWS)
twice[0][0] = 28
check("a number used twice is refused", bool(batched_rows.faults(laid(rows=twice))))
moved = [[ROWS[0][4], *ROWS[0][1:4], ROWS[0][0], ROWS[0][5]], *ROWS[1:]]
check("a printed number that has moved is refused", any("3 is printed there" in f for f in batched_rows.faults(laid(rows=moved))))
wrong("a clue answered with another row's number", "Row A's clues are answered", lambda p: p["offGrid"][0].update(solution="36"))
wrong("a heading that is missing", "not under Row A to Row F", lambda p: p["offGrid"][5].pop("heading"))
wrong("a clue too few in a row", "Row F has 4 clues for its 5", lambda p: p["offGrid"].pop())
wrong("squares that hold another kind", "the numbers 1 to 36", lambda p: p.update(squaresHold="1 to 22"))

check("values stand beside this way", not any("openGrid" in f for f in square_values.faults(good)), square_values.faults(good))
check("but beside no other", any("openGrid" in f for f in square_values.faults({**good, "openGrid": {}})))
check("the solver is told what a square takes", "FROM 1 TO 36" in "\n".join(solve_packet.figure_board_lines(good)))

typed = {"grid": ["*" * 6] * 6, "multi": [[y, x, f"{v}"] for y, r in enumerate(ROWS, 1) for x, v in enumerate(r, 1)]}
for m in [m for m in typed["multi"] if len(m[2]) == 1]:
    y, x, v = m
    typed["grid"][y - 1] = typed["grid"][y - 1][:x - 1] + v + typed["grid"][y - 1][x:]
    typed["multi"].remove(m)
rows, why = hand_answers.typed_squares(good, typed)
check("a print of whole numbers is read where squares hold values", why is None and rows == [[str(v) for v in r] for r in ROWS], why)
check("and nowhere else", "not read to say so" in hand_answers.typed_squares({"preamble": ""}, typed)[1])

sys.exit(1 if fails else 0)
