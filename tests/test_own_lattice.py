"""OWN_LATTICE: own_lattice finds a grid's lattice by the cut of its own cells where clue text round it moves the window's cut
(plain script, no pytest)."""
import numpy as np

import _path
import file_archive_org_puzzles as fa

assert _path.__file__
grid = ("..#....", ".#.#.#.", "#.....#", "..#.#..", "#.....#", ".#.#.#.", "....#..")
other = ("#.....#", ".#.#.#.", "..#.#..", "....#..", "..#.#..", ".#.#.#.", "#.....#")
rng = np.random.default_rng(3)
pitch, ox, oy = 40, 330, 150
win = np.full((800, 900), 255, np.uint8)
# clue text: dense dark word-bars in lines all round the grid
for y in range(10, 790, 14):
    x = 10
    while x < 880:
        n = int(rng.integers(20, 60))
        if not (ox - 15 < x < ox + 7 * pitch + 15 and oy - 15 < y < oy + 7 * pitch + 15):
            win[y:y + 9, x:x + n] = 20
        x += n + 12
# the grid: blocks black, light cells paper with a heavy letter in the middle of some
for i, row in enumerate(grid):
    for j, ch in enumerate(row):
        y, x = oy + i * pitch, ox + j * pitch
        if ch == "#":
            win[y:y + pitch, x:x + pitch] = 15
        elif (i + j) % 3 == 0:
            win[y + 12:y + 28, x + 14:x + 26] = 30
for k in range(8):  # the rules
    win[oy + k * pitch - 1:oy + k * pitch + 1, ox:ox + 7 * pitch + 1] = 15
    win[oy:oy + 7 * pitch + 1, ox + k * pitch - 1:ox + k * pitch + 1] = 15
got = fa.own_lattice(win, grid, sides=(200, 400))
assert got is not None and got[1] >= fa.OWN_LATTICE_BLOCKS and got[2] == 49, got
assert abs(got[4] - pitch) <= 1.5 and abs(got[3][0] - ox) <= 4 and abs(got[3][1] - oy) <= 4, got
# the same picture under another grid is no lattice at the bar
wrong = fa.own_lattice(win, other, sides=(200, 400))
assert wrong is None or wrong[1] < fa.OWN_LATTICE_BLOCKS or wrong[2] < 49, wrong
# a window of text alone holds none
assert (lambda r: r is None or r[1] < fa.OWN_LATTICE_BLOCKS)(fa.own_lattice(np.where(win < 100, 15, 255).astype(np.uint8)[:140], grid, sides=(200, 400)))
print("ok")
