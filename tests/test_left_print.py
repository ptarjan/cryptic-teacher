#!/usr/bin/env python3
# LEFT_PRINT, GROWN_BOX: a window of one numbered column with a news column left of it is cut from that print, and a grown read's windows
# move out to its crop.
#
#     python3 tests/test_left_print.py
#
# Telegraph 1963-10-12: the article's boxes (x 2977-3135) stood level with the list's lines (numbers at x 3148-3168), so "makeshift 8
# Jousting: perhaps at windmills?" opened on no number; the window's top (3685) stood under the lists' first lines, and the grown read's words
# over it were dropped by columns(). In memory, a fake HOME.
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


def box(x0, y0, x1, text, h=28):
    return (x0, y0, x1, y0 + h, text)


article = [box(2977, 3000 + 30 * i, 3133, f"article words {i}") for i in range(14)]
numbers = (1, 8, 9, 12, 13, 14)
lines = [box(3150 + (i % 3) * 6, 3000 + 60 * i, 3600, f"{n} Clue text of the light") for i, n in enumerate(numbers)]
tails = [box(3189, 3030 + 60 * i, 3500, "its second line (7)") for i in range(len(numbers))]
window = article + lines + tails
check("one numbered column, print left of it: cut one px left of the numbers", [3149], fa.window_cuts(window, 28))
check("the article is a sub-column of its own", 2, len(fa.sub_columns([[w] for w in window], 28)))
check("no box of the list is in the article's sub-column", True,
      all(w[0] < 3149 for part in fa.sub_columns([[w] for w in window], 28)[0] for w in part))
fa.LEFT_PRINT = False
check("LEFT_PRINT off: one column, no cut", [], fa.window_cuts(window, 28))
fa.LEFT_PRINT = True
check("nothing left of the numbers: not cut", 1, len(fa.sub_columns([[w] for w in lines + tails], 28)))
# The guard of the several-column cut stands: lines across the cut (more than a third of the numbered lines) make no cut.
across = [box(3100, 3030 + 60 * i, 3500, "a line across the cut") for i in range(len(numbers))]
check("lines run across the cut: no cut", [], fa.window_cuts(lines + across, 28))

# A table's figures (tests/test_sub_numbered.py's): the right column's 4 8 2 6 hold a LIST_PREFIX run, the cluster as a whole (4 8 2 6 1) falls
# as often as it rises, and the figures beside them are no other print column: not cut.
table = [[box(2040, 100 + 40 * i, 2219, f"{n} Winner of the race", h=20), box(2221, 105 + 40 * i, 2391, f"{m} Runner up in the race", h=20)]
         for i, (n, m) in enumerate(((9, 4), (3, 8), (7, 2), (5, 6), (8, 1)))]
check("a table's figures are no print columns", [], fa.window_cuts([w for row in table for w in row], 20))
check("the table is one sub-column", 1, len(fa.sub_columns(table, 20)))

# GROWN_BOX: the edges a grown crop moved are the windows' outer edges; a window under the grid keeps its top.
grid = (3335, 4130, 4079, 4888)
over = (3685, 3620, 4116, 3062)
check("the layout's windows", [(3062, 3620, 3620, 3685), (3620, 4116, 4116, 3685)], fa.windows(grid, None, 40, over))
moved = fa.moved_edges(None, (3062, 3685, 4116, 4130), (2977, 2843, 4116, 4972))
check("moved edges", (2977, 2843, None, 4972), moved)
check("a second reader's edge widens, an unmoved one stays", (2970, 2843, None, 4972),
      fa.moved_edges(moved, (3062, 3685, 4116, 4130), (2970, 3685, 4116, 4130)))
token = fa.GROWN_BOX.set(moved)
check("the grown windows", [(2977, 3620, 3620, 2843), (3620, 4116, 4116, 2843)], fa.windows(grid, None, 40, over))
under = fa.windows(grid, None, 40)
check("a window under the grid keeps its top", True, all(w[3] == grid[3] - 5 for w in under))
fa.GROWN_BOX.reset(token)
check("reset: as laid", [(3062, 3620, 3620, 3685), (3620, 4116, 4116, 3685)], fa.windows(grid, None, 40, over))

if fails:
    raise SystemExit(f"{fails} failed")
print("ok")
