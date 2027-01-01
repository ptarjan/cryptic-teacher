#!/usr/bin/env python3
# A magic square of whole numbers and halves whose clues are sums on its squares (squaresHold "halves", Listener 2023): the preamble gives
# the form, a right page passes, and each wrong copy is refused.
#
#     python3 tests/test_square_sums.py
import copy
import sys

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import hand_answers
import solve_packet
import source_rows
import square_sums
import square_values

ROWS = [r.split() for r in ("106½ 78½ 50½ 47 19 162½ 134½", "5 148½ 145 117 89 61 33", "75 71½ 43½ 15½ 159 131 103", "169½ 141½ 113½ 85½ 57½ 29½ 1½",
                            "68 40 12 155½ 127½ 99½ 96", "138 110 82 54 26 22½ 166", "36½ 8½ 152 124 120½ 92½ 64½")]
GIVEN = [(5, 0), (0, 2), (6, 3), (2, 6)]
SAYS = ("The completed diagram is a magic square; each row, column and the two main diagonals sum to the same total. "
        "There is a biliteral indication to each square; thus DL would refer to the number in the centre square.")
#: Each line with its answer, or None where it has no one answer.
LINES = [("1, 18, 4, 13, 6, ——, 15, 2, BM/4", "10"), ("1, 1, 2, 3, 5, 8, 13, —— AL − BJ", "21"), ("… 74½, 90½, 110½, ——, 162½, 194½, GH", "134½"),
         ("What is its area? DP", "124"), ("How many doubles matches must be played, and how many singles? DH doubles; (AJ)(EH) singles.", None),
         ("FK − GK = CN(reversed) = BJ − EP", None), ("(AJ)(Perfect cube) = BM = (BK + BP)/2", None), ("(FK)(GK) = 13493 where FK > GK", None)]


def page(rows=ROWS, solved=True, **more):
    off = [{"clue": {"text": text}, **({} if not solved else {"noAnswer": True} if answer is None else {"notEntered": True, "solution": answer})}
           for text, answer in LINES]
    return {"id": "sums-1", "preamble": SAYS, "dimensions": {"cols": 7, "rows": 7}, "openGrid": {"ownNames": True}, "looseClues": True,
            "marked": [{"x": x, "y": y, "text": ROWS[y][x]} for x, y in GIVEN], "offGrid": off,
            "edgeLabels": {"top": {"labels": list("ABCDEFG")}, "right": {"labels": list("HJKLMNP")}},
            "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 7, "clue": {"lines": []},
                         "solution": "".join(row) if solved else None, **({"split": "/".join(row)} if solved else {})}
                        for y, row in enumerate(rows)], **more}


def laid(**kw):
    p = page(**kw)
    square_sums.lay(p)
    return p


def wrong(name, words, change, **kw):
    p = laid(**kw)
    change(p)
    got = square_sums.faults(p)
    check(name, any(words in f for f in got), got)


good = laid()
check("the preamble gives the form", (good["squaresHold"], good["numeric"]) == ("halves", True))
check("a right page passes", not square_sums.faults(good), square_sums.faults(good))
check("and by its squares' own check", not square_values.faults(good), square_values.faults(good))
check("one not solved yet passes", not square_sums.faults(laid(solved=False)))
for name, more in {"no magic square said": {"preamble": SAYS.replace("magic ", "")}, "no two letters to a square": {"preamble": SAYS.split(". ")[0] + "."},
                   "no half printed": {"marked": [{"x": 0, "y": 2, "text": "75"}]}, "a letter too few beside the rows": {"edgeLabels": {**good["edgeLabels"], "right": {"labels": list("HJKLMN")}}}}.items():
    p = laid(**more)
    check(f"{name}: no form", "squaresHold" not in p and "numeric" not in p)
    check(f"{name}: the kind is refused", "the preamble does not say" in " ".join(square_sums.faults({**good, **more})))

swapped = copy.deepcopy(ROWS)
swapped[0][0], swapped[0][1] = swapped[0][1], swapped[0][0]
wrong("two numbers changed about break the sums", "the grid", lambda p: None, rows=swapped)
moved = [[ROWS[0][5], *ROWS[0][1:5], ROWS[0][0], ROWS[0][6]], *ROWS[1:]]
wrong("a printed number that has moved", "162½ is printed there", lambda p: None, rows=moved)
wrong("a line answered with another number", "1-offgrid: its sum comes to 10", lambda p: p["offGrid"][0].update(solution="11"))
wrong("an answer not said to be in no light", "1-offgrid: its sum comes to 10", lambda p: p["offGrid"][0].pop("notEntered"))
wrong("a line that has an answer, filed as one that has none", "1-offgrid: its sum comes to 10", lambda p: p["offGrid"].__setitem__(0, {"clue": p["offGrid"][0]["clue"], "noAnswer": True}))
wrong("an equation not marked noAnswer", "6-offgrid: it gives no one number", lambda p: p["offGrid"][5].pop("noAnswer"))
for what, text in {"a false equation": "FK − GK = CN", "a factor that is no cube": "(AJ)(Perfect cube) = AK", "a condition not met": "(FK)(GK) = 13493 where GK > FK"}.items():
    wrong(what, "do not make it true", lambda p, text=text: p["offGrid"][5]["clue"].update(text=text))
wrong("a line that names no square", "names no square", lambda p: p["offGrid"][0]["clue"].update(text="1, 2, 3, ——"))
wrong("a sum that is no whole number or half", "no whole number or half", lambda p: p["offGrid"][0]["clue"].update(text="1, 2, —— AJ/4"))

check("values stand beside ownNames for halves alone", any("openGrid" in f for f in square_values.faults({**good, "squaresHold": "1 to 36"})))
for bad in ("0", "07", "1000", "106½½"):
    p = copy.deepcopy(good)
    p["entries"][1].update(solution=p["entries"][1]["solution"].replace("5", bad, 1), split=bad + p["entries"][1]["split"][1:])
    check(f"{bad} is no value", bool(square_values.faults(p)))
check("a half is an answer's there, and not on a page of numbers", source_rows.is_grid_answer("106½", good) and not source_rows.is_grid_answer("106½", {"numeric": True}))
check("the solver is told what a square takes", "HALF" in "\n".join(solve_packet.figure_board_lines(good)).upper())

typed = {"grid": ["".join(v if len(v) == 1 else "*" for v in r) for r in ROWS],
         "multi": [[y, x, v.replace("½", "H")] for y, r in enumerate(ROWS, 1) for x, v in enumerate(r, 1) if len(v) > 1]}
rows, why = hand_answers.typed_squares(good, typed)
check("a typed print's H is a half", why is None and rows == ROWS, why)

sys.exit(1 if fails else 0)
