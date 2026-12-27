"""grid_verdict.screen_spec: a barred book's list is not held to the blocked 15x15 totals, a blocked one still is, and a
barred book is never held clues-only as a 15x15 (plain script, no pytest)."""
import sys

import _path  # puts tools/ on sys.path
import acquire_book
import clues_only
import grid_verdict
from _check import quiet_want_got_args as check, fails

# A barred 12x12's list: every square checked or close to it, so far past a blocked grid's cells.
across = [(n, 8, None) for n in range(1, 25)]
down = [(n, 8, None) for n in range(25, 49)]

check("a barred list passes on its own limits", [], grid_verdict.screen_spec(across, down, "barred"))
check("the same list is still refused as a blocked 15x15", True,
      any("on file sums to" in r for r in grid_verdict.screen_spec(across, down)))
check("a barred list missing most clues is refused", 1, len(grid_verdict.screen_spec(across[:5], down[:5], "barred")))
check("the Listener book is barred", True, clues_only.book_barred("listenercrosswor0000unse"))
check("a Herald book is not", False, clues_only.book_barred("heraldcrosswordb0000calu"))
path, problems = acquire_book.file_clues_only({"book_number": 8}, across, down, "listenercrosswor0000unse", None)
check("a barred book writes no clues-only record", (None, True), (path, "size is not known" in problems[0]))

sys.exit(1 if fails else 0)
