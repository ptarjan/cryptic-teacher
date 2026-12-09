#!/usr/bin/env python3
# SUB_NUMBERED: a clue window holding narrow print sub-columns is cut at its own clue-number clusters before merge_rows joins a row;
# HALVES_DROPPED: the two halves of a word another clue holds whole are dropped with the clue they were laid in.
#
#     python3 tests/test_sub_numbered.py
#
# times-940 (1933-02-10): "Garment that Chan-" (x 2061-2219, y 3251) and "26 It would be out of" (x 2221-2405, y 3259) stand 2 px apart
# in one window, and every box on a row was joined: "11 Garment that Chan- 26 It would be out of". In memory, a fake HOME.
import _path  # puts tools/ on sys.path
import os
import tempfile

os.environ["HOME"] = tempfile.mkdtemp()
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


def box(x0, y0, text, w=150, h=20):
    return (x0, y0, x0 + w, y0 + h, text)


# Two print columns 180 px apart: numbers rise down each, the second column's first line starts 2 px right of the first's ends.
left = [box(2040, 100 + 40 * i, f"{n} Clue line {n} of the left", w=179) for i, n in enumerate((1, 6, 9, 10, 11))]
right = [box(2221, 105 + 40 * i, f"{n} Clue line {n} of the right", w=170) for i, n in enumerate((19, 21, 22, 25, 26))]
# a row's two boxes, one per column, with the right one a few px lower (the readers' boxes: no shared band within a box)
rows = [[a, b] for a, b in zip(left, right)]
groups = fa.sub_columns(rows, 20)
check("two number columns are two sub-columns", 2, len(groups))
check("each row's left box stays in the left", [[a[4]] for a in left], [[p[0][4]] for p in [r for r in groups[0]]])
check("each row's right box goes right", [[b[4]] for b in right], [[p[0][4]] for p in [r for r in groups[1]]])
merged = [fa.merge_rows([(w[1], w[3], w[0], w[2], w[4]) for part in g for w in part]) for g in groups]
check("no merged line holds both columns", False, any("left" in l[4] and "right" in l[4] for m in merged for l in m))

# One number column, or numbers in no clue order (a table's figures), leave the window as it was.
one = [[b] for b in left]
check("one column is not cut", [one], fa.sub_columns(one, 20))
table = [[box(2040, 100 + 40 * i, f"{n} Winner of the race", w=179), box(2221, 105 + 40 * i, f"{m} Runner up in the race", w=170)]
         for i, (n, m) in enumerate(((9, 4), (3, 8), (7, 2), (5, 6), (8, 1)))]
check("a table's figures are no print columns", [table], fa.sub_columns(table, 20))
check("numbers in clue order but the one restart (ACROSS to DOWN)", 1, len(fa.number_columns(
    fa.opening_numbers([box(2040, 100 + 40 * i, f"{n} Word of the clue") for i, n in enumerate((1, 5, 9, 12, 1, 2, 4))]), 20)))

# The cut is not made when most of the first column's lines run across it (a recogniser's one box over both).
joined = [[box(2040, 100 + 40 * i, f"{n} Clue line {n} of the left and then the right", w=380)] for i, n in enumerate((1, 6, 9, 10))] + \
         [[box(2221, 100 + 40 * i, f"{n} Clue line", w=170)] for i, n in enumerate((19, 21, 22, 25))]
check("boxes across the gutter are left whole", 1, len(fa.sub_columns(joined, 20)))

# SUB_NUMBERED off: the window is as it was.
fa.SUB_NUMBERED = False
check("switched off", [rows], fa.sub_columns(rows, 20))
fa.SUB_NUMBERED = True

# HALVES_DROPPED: 8 down of times-940 took the halves of "warren" ("war-" / "ren") from 2 down's lines.
others = {"2-down": "Come along, the dogs are in the warren already (hidden)."}
check("halves of a word the other clue holds whole", False, fa.drops_orphans(
    "City famed for its dogs are in the war-good temper, ren already hidden", "City famed for its good temper.", others))
check("a word no other clue holds is lost", True, fa.drops_orphans(
    "City famed for its dogs are in the war-good temper, ren already hidden", "City famed for its good temper.", {"2-down": "Come along."}))

if fails:
    raise SystemExit(f"{fails} failed")
print("ok")
