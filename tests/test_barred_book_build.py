#!/usr/bin/env python3
# Does a barred book's held clue list, its printed numbers kept, become the one
# barred grid its answers settle, and nothing where they do not settle one?
#
#     python3 tests/test_barred_book_build.py
import sys

import _path  # puts tools/ on sys.path
import clues_only
from _check import got_want_expected_brackets as check, fails
from reconstruct_grid import light_cells

# Two of the book's grids, their squares filled with made-up letters. The second is not quite its own half turn, so
# a list for it that is not known whole could be short of a clue.
DNB = ["....b.+..b..", "....b....+r.", "rrrrb....b..", "...bbrrr.b.b", "rrrrb.b..bb.", "..b.++bb.b..",
       ".bb..+rb....", "b.b....++rr.", "..brrr.b....", "..b....+rrr.", "rrb..b.b....", "....r......."]
CIPHER = [".b..br.b..b.", ".b..b..+rrr.", "rrrrb..b....", "..b.+rrb....", "..bbb..b.rr.", "+.b.b+bb.b.b",
          "..b.br.bbbr.", "rr..b..b.b..", "....+rrb....", "....b..+rr+.", "r+rrb..b..b.", ".....r......"]


def held(pid, bars):
    """(record, answers): the held list of a book puzzle with this grid, and the letters its squares hold."""
    cells = light_cells(bars)
    lights = {d: sorted(n for n, way in cells if way == d) for d in clues_only.DIRECTIONS}
    record = {"id": pid, "number": int(pid.split("-")[1]), "series": "book", "name": "Listener crossword", "year": 2002,
              "dimensions": {"cols": 12, "rows": 12}, "preamble": "Every answer is entered in code.",
              "source": {"url": "https://archive.org/details/listenercrosswor0000unse",
                         "acquiredBy": "tools/acquire_book.py", "acquiredOn": "2026-10-06"},
              "clues": {d: [{"number": n, "length": len(cells[n, d]),
                             "clue": {"text": f"Clue {n} {d}", "enumeration": str(len(cells[n, d]))}} for n in ns]
                        for d, ns in lights.items()}}
    return record, {d: ["".join(chr(65 + (y * 41 + x * 17 + y * x * 5) % 26) for y, x in cells[n, d]) for n in ns]
                    for d, ns in lights.items()}


def built(record, answers, **bound):
    """(the grid built or None, the reasons it was not)."""
    puzzle, problems = clues_only.promote(record, answers, **bound)
    return puzzle and puzzle.get("bars"), problems


record, answers = held("book-31044", DNB)
puzzle, problems = clues_only.promote(record, answers)
check("the answers settle the grid", (problems, puzzle and puzzle.get("bars")), ([], DNB))
if puzzle:
    check("each clue is on its printed number", [e["clue"]["text"] for e in puzzle["entries"]],
          [f"Clue {e['number']} {e['direction']}" for e in puzzle["entries"]])
    check("the instructions stay", puzzle.get("preamble"), record["preamble"])
check("one answer unknown, its count and crossings place it",
      built(record, {**answers, "across": [None, *answers["across"][1:]]}), (DNB, []))
wrong = "Q" * len(answers["across"][0])
check("a wrong answer settles nothing", built(record, {**answers, "across": [wrong, *answers["across"][1:]]})[0], None)
grid, problems = built(record, {d: [None] * len(answers[d]) for d in answers}, max_nodes=2000)
check("a search that ends on its bound settles nothing", (grid, "stopped" in " ".join(problems)), (None, True))

loose, letters = held("book-31044", CIPHER)
grid, problems = built(loose, letters)
check("a grid with room for a lost clue is not settled", (grid, "clue would be lost" in " ".join(problems)), (None, True))
check("the same list, its page proving it whole, is", built({**loose, "id": "book-31029"}, letters), (CIPHER, []))

check("a numbered list is solvable cold", clues_only.cold_solvable(record), True)
for light in record["clues"]["down"]:
    light.pop("number")
check("a list with numbers one way only has no builder", clues_only.builder(record), None)

print("FAIL" if fails else "ok   a barred book's numbered list becomes the one grid its answers settle")
sys.exit(1 if fails else 0)
