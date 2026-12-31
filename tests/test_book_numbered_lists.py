#!/usr/bin/env python3
# A book puzzle whose across and down lists are each numbered from 1, the down lights in an order of the page's own
# (book-9037): the bars and the numbers come from the answers.
#
#     python3 tests/test_book_numbered_lists.py
import copy

import _path  # puts tools/ on sys.path
import apply_solution
import numbered_lists
import puzzle_integrity
from _check import silent_noted_got_want as check, fails as failed


def light(text, count):
    return {"clue": {"text": text, "enumeration": str(count)}, "length": count}


RECORD = {"id": "book-9037", "number": 9037, "series": "book", "dimensions": {"cols": 4, "rows": 4},
          "numberedLists": [{"name": "Across", "way": "across", "lines": [1, 4]}, {"name": "Down", "way": "down", "lines": [1, 4]}],
          "source": {"url": "https://example.org", "acquiredBy": "tools/acquire_book.py", "acquiredOn": "2026-10-06"},
          "clues": {"across": [light("First across words", 4), light("Second across words", 2), light("Third across words", 2),
                               light("Fourth across words", 4), light("Fifth across words", 4)],
                    "down": [light("Right hand column", 4), light("Left hand column", 4), light("Second column top", 2),
                             light("Second column foot", 2), light("Third column down", 4)]}}
# Rows ABCD, EF|GH, IJKL, MNOP; the second column is cut in half.
FILL = {"across": ["ABCD", "EF", "GH", "IJKL", "MNOP"], "down": ["DHLP", "AEIM", "BF", "JN", "CGKO"]}
puzzle, by_id, problems = apply_solution.promote_clues_only(RECORD, FILL)
check("built", problems, [])
puzzle = puzzle or {"entries": []}
check("the bars", puzzle.get("bars"), ["....", ".+..", "....", "...."])
check("a number each, or both", puzzle.get("squareLabels"),
      [["1 2", "3", "5", "1"], ["2", "", "3", ""], ["4", "4", "", ""], ["5", "", "", ""]])
check("each answer at its own clue", {e["label"]: ((by_id or {}).get(f"{e['number']}-{e['direction']}"), e["clue"]["text"])
                                      for e in puzzle["entries"] if e["direction"] == "down"},
      {f"{n} Down": (word, light["clue"]["text"]) for n, (word, light) in enumerate(zip(FILL["down"], RECORD["clues"]["down"]), 1)})
flags = []
for look in (puzzle_integrity.check_paths, puzzle_integrity.check_numbering, puzzle_integrity.check_clue_groups):
    look(puzzle, flags)
check("the checks pass", flags, [])
wrong = copy.deepcopy(puzzle)
if wrong.get("numberedLists"):
    wrong["numberedLists"][1]["numbers"][0] = 9
check("numbers that skip one are refused", len(numbered_lists.faults(wrong, puzzle.get("bars"))), 1)
check("a down answer that crosses nothing", len(apply_solution.promote_clues_only(RECORD, {**FILL, "down": ["DHLP", "AEIM", "BF", "JX", "CGKO"]})[2]), 1)
check("two ways to place the down answers", numbered_lists.fitted(["TOT", "EWE", "NON"], ["TEN", "TEN", "OWO"], 3)[0], None)
check("across answers that overrun a row", numbered_lists.fitted(["TO", "TE", "WENON"], ["TEN", "TEN", "OWO"], 3)[0], None)
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
