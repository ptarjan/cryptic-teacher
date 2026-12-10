#!/usr/bin/env python3
# Does trove_solution_ocr.zone_window keep a Canberra puzzle from taking a zone its grid cannot vouch for
# (the paper repeats grid shapes: a host printing yesterday's solution holds the grid of the day before it)?
#
#     python3 tests/test_zone_window.py
#
# No image is read: the rivals' grids are put in the grid cache directly.
import datetime
from pathlib import Path

import _path  # puts tools/ on sys.path
import trove_solution_ocr as t

G = ["..#", "...", "#.."]
H = ["#..", "...", "..#"]
D = datetime.date


def world(rows):
    """articles [(day, dir, solution)] for rows [(name, day, grid)], the grids in the cache."""
    out = []
    for name, day, grid in rows:
        d = Path("/trove") / name
        t._ZONE_RIVALS[d / "grid.jpg"] = grid
        out.append((day, d, False))
    return out


def window(rows, day, sday):
    arts = world([("mine", day, G)] + rows)
    imgs, twin = t.zone_window(arts, Path("/trove/mine"), G, day, sday)
    return sorted(i.parent.name for i in imgs), twin


# canberra-841129: 11-29, a host on 12-06 (lag 7) whose own puzzle has the same grid: unsettled.
got = window([("host", D(1984, 12, 6), G)], D(1984, 11, 29), D(1984, 12, 6))
assert got[1], got
# A same-grid puzzle the day before the host (880916 and 09-22): the zone is its, not mine's.
assert window([("yest", D(1988, 9, 22), G), ("host", D(1988, 9, 23), H)], D(1988, 9, 16), D(1988, 9, 23))[1]
# A longer lag with no puzzle of its grid in the window stands, and every other grid is a rival, as before.
got = window([("a", D(1988, 3, 21), H), ("b", D(1988, 3, 22), H)], D(1988, 3, 19), D(1988, 3, 22))
assert got == (["a", "b"], False), got
# A lag of one: only the puzzles of my day are rivals (the host prints yesterday's solution)...
got = window([("other_day", D(1989, 10, 8), H), ("same_day", D(1989, 10, 9), H), ("host", D(1989, 10, 10), H)],
             D(1989, 10, 9), D(1989, 10, 10))
assert got == (["same_day"], False), got
# ...an earlier puzzle of my grid is no twin (851114: the 11-07 and 11-12 ones)...
got = window([("old", D(1985, 11, 7), G), ("old2", D(1985, 11, 12), G), ("host", D(1985, 11, 15), H)],
             D(1985, 11, 14), D(1985, 11, 15))
assert got == ([], False), got
# ...but one of my own day (the other series) leaves the zone either's.
assert window([("twin", D(1985, 11, 14), G), ("host", D(1985, 11, 15), H)], D(1985, 11, 14), D(1985, 11, 15))[1]
# 851107 on the same host: a lag of 8 with the two later puzzles of its grid in the window.
assert window([("t1", D(1985, 11, 12), G), ("t2", D(1985, 11, 14), G), ("host", D(1985, 11, 15), H)],
              D(1985, 11, 7), D(1985, 11, 15))[1]

import file_trove_puzzles as ftp
row = {"id": "canberra-880916", "inputs": "x", "zoneAt": "2026-12-10T20:00:00+00:00", "zonePair": ""}
assert ftp.due_reason(row, "x", None, short=True) == ftp.SOLUTION_ZONE_READ
row["zoneAt"] = "2999-01-01T00:00:00+00:00"
assert ftp.due_reason(row, "x", None, short=True) is None
print("ok")
