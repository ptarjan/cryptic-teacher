#!/usr/bin/env python3
# A blocked book grid with a clue under the heading DIAGONAL: the light is placed from its printed number (book-9033).
#
#     python3 tests/test_book_diagonal_light.py
import copy

import _path  # puts tools/ on sys.path
import apply_solution
import clues_only
import puzzle_integrity
from _check import silent_noted_got_want as check, fails as failed


def light(text, **more):
    return {"clue": {"text": text, "enumeration": "3"}, "length": 3, **more}


def promoted(record, fill):
    return apply_solution.promote_clues_only(record, fill)


RECORD = {"id": "book-9033", "number": 9033, "series": "book", "grid": ["...", ".#.", "..."],
          "source": {"url": "https://example.org", "acquiredBy": "tools/acquire_book.py", "acquiredOn": "2026-10-06"},
          "clues": {"across": [light("First clue words"), light("Third clue words")],
                    "down": [light("Second clue words"), light("Fourth clue words")]}}
FILL = {"across": ["CAT", "BEN"], "down": ["COB", "TIN"]}
check("no diagonal, as ever", promoted(RECORD, FILL)[2], [])
check("a diagonal nobody clued is refused", len(promoted(RECORD, {**FILL, clues_only.DIAGONAL: ["CON"]})[2]), 1)

# Rows CAT, OWE, BEN: 1 starts a light each way, 3 a down light alone.
OPEN = copy.deepcopy(RECORD)
OPEN["grid"] = ["...", "...", "..."]
OPEN["clues"]["across"].insert(1, light("Middle clue words"))
OPEN["clues"]["down"].insert(1, light("Middle down words"))
OPEN["clues"]["diagonal"] = [light("Corner clue words", number=1)]
WHOLE = {"across": ["CAT", "OWE", "BEN"], "down": ["COB", "AWE", "TEN"], "diagonal": ["CWN"]}
problems = promoted(OPEN, WHOLE)[2]
check("both directions of the number are taken", [p.split(":")[0] for p in problems], ["1-diagonal"])

OPEN["clues"]["diagonal"][0]["number"] = 3
puzzle, by_id, problems = promoted(OPEN, {**WHOLE, "diagonal": ["TWB"]})
check("placed", problems, [])
line = [e for e in (puzzle or {}).get("entries", ()) if e.get("cells")]
check("its squares", [(e["number"], e["direction"], [(c["x"], c["y"]) for c in e["cells"]]) for e in line],
      [(3, "across", [(2, 0), (1, 1), (0, 2)])])
check("its own list", [g["heading"] for g in (puzzle or {}).get("clueGroups", ())], ["DIAGONAL", "ACROSS", "DOWN"])
check("each answer at its light", [(by_id or {}).get(i) for i in ("3-across", "3-down", "4-across")], ["TWB", "TEN", "OWE"])
flags = []
for look in (puzzle_integrity.check_paths, puzzle_integrity.check_clue_groups):
    look(puzzle or {}, flags)
check("the path checks pass", flags, [])
check("letters that do not cross are refused", len(promoted(OPEN, {**WHOLE, "diagonal": ["TOB"]})[2]), 1)
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
