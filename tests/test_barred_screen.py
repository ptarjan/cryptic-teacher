"""grid_verdict.screen_spec: a barred book's list is not held to the blocked 15x15 totals, a blocked one still is, and a
barred book is never held clues-only as a 15x15. acquire_book.settle_barred: such a book's list is filed with the grid
its printed answers settle, and with none when they settle none (plain script, no pytest)."""
import json
import random
import sys
import tempfile
from argparse import Namespace
from pathlib import Path

import _path  # puts tools/ on sys.path
import acquire_book
import clues_only
import grid_verdict
import puzzle_io
import puzzle_paths
import reconstruct_grid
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

# Listener No 2979's grid (turned upside down, as in test_barred_grid.py) under made-up letters and clues, the book's key
# printed as a list.
BOOK = "listenercrosswor0000unse"
GRID = ("....b.+..b..", "....b....+r.", "rrrrb....b..", "...bbrrr.b.b", "rrrrb.b..bb.", "..b.++bb.b..",
        ".bb..+rb....", "b.b....++rr.", "..brrr.b....", "..b....+rrr.", "rrb..b.b....", "....r.......")
draw = random.Random(2)
SQUARES = ["".join(draw.choice("ABCDEFGHJKLMNOPQRSTUVWXYZ") for _ in row) for row in GRID]
LIGHTS = {k: "".join(SQUARES[y][x] for y, x in cells) for k, cells in reconstruct_grid.light_cells(GRID).items()}
THINGS = ["river", "castle", "garden", "winter", "soldier", "painter", "island", "candle", "bridge", "doctor", "market",
          "forest"]


def book_list(direction):
    return [[n, len(w), "plain", {"clue": " ".join(draw.sample(THINGS, 4)).capitalize(), "enumeration": str(len(w))}]
            for (n, d), w in LIGHTS.items() if d == direction]


def key(without=()):
    return "\n".join(d.upper() + ": " + ", ".join(f"{n} {w.title()}" for (n, dd), w in LIGHTS.items()
                                                  if dd == d and (n, d) not in without) + "." for d in ("across", "down"))


def filed(text, write=True):
    """(what settle_barred returned, the report's row, the puzzle filed or None) for a book of that one list."""
    job = {"book_number": 8, "setter": None, "preamble": None, "across": book_list("across"), "down": book_list("down")}
    rows = {8: {"book_number": 8, "status": "clues-only-refused"}}
    with tempfile.TemporaryDirectory() as tmp:
        n = acquire_book.settle_barred(Namespace(identifier=BOOK, file=write), [job], rows, text, Path(tmp))
        got = list(Path(tmp).glob("book-*.json"))
        return n, rows[8], puzzle_io.read_puzzle_file(got[0]) if got else None


# The sizes are the series' filed barred grids'; here two of a corpus of this test's own, and a blocked one.
corpus = puzzle_paths.PUZZLE_DIR
with tempfile.TemporaryDirectory() as tmp:
    puzzle_paths.PUZZLE_DIR = Path(tmp)
    (Path(tmp) / "listener" / "1990").mkdir(parents=True)
    for number, cols, rows, barred in ((1, 13, 11, True), (2, 12, 12, True), (3, 15, 15, False), (4, 12, 12, True)):
        held = {"id": f"listener-{number}", "dimensions": {"cols": cols, "rows": rows}, "entries": [],
                **({"bars": ["." * cols] * rows} if barred else {})}
        (Path(tmp) / "listener" / "1990" / f"listener-{number}.json").write_text(json.dumps(held))
    sizes = acquire_book.barred_sizes(BOOK)
    check("the sizes tried are those of the series' barred grids", [(12, 12), (13, 11)], sizes)
    check("a book of no known series has none", [], acquire_book.barred_sizes("heraldcrosswordb0000calu"))
puzzle_paths.PUZZLE_DIR = corpus
acquire_book.barred_sizes = lambda _identifier: sizes

n, row, puzzle = filed(key())
check("a list its key settles is filed", (1, "barred-settled", "filed unsolved", None),
      (n, row["status"], row.get("filing"), row.get("filing_problems")))
check("... with the grid worked out, said not to be the page's, and no answers",
      (list(GRID), {"cols": 12, "rows": 12}, "reconstructed", "unsolved", {None}),
      puzzle and (puzzle["bars"], puzzle["dimensions"], puzzle["source"]["gridOrigin"], puzzle["solutions"]["origin"],
                  {e.get("solution") for e in puzzle["entries"]}))
check("... each clue on its light", {(n, d): len(w) for (n, d), w in LIGHTS.items()},
      puzzle and {(e["number"], e["direction"]): e["length"] for e in puzzle["entries"]})
n, row, puzzle = filed(key(), write=False)
check("without --file the grid is reported and nothing written", (0, "barred-settled", None), (n, row["status"], puzzle))
n, row, puzzle = filed(key(without=list(LIGHTS)[::5]))
check("a key short of a fifth of the answers files nothing", (0, "clues-only-refused", None, True),
      (n, row["status"], puzzle, row["barred_grid"].startswith(("several", "stopped"))))
n, row, puzzle = filed("no answers here")
check("a book with no key files nothing", (0, "clues-only-refused", None), (n, row["status"], puzzle))
acquire_book.barred_sizes = lambda _identifier: []
n, row, puzzle = filed(key())
check("nor does one whose sizes nobody knows", (0, "clues-only-refused", None), (n, row["status"], puzzle))

sys.exit(1 if fails else 0)
