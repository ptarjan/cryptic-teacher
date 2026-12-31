#!/usr/bin/env python3
"""A board of hexagons whose page heads a third list, Up (`board.third`, tools/third_way.py): made-up, seven hexagons, 3 starting a
light each way; filed from a book's clues-only record, checked, tagged and told to a solver."""
import copy
import sys

import _path  # puts tools/ on sys.path
import apply_solution
import clues_only
import groups
import puzzle_integrity
import puzzle_tags
import solve_packet
import third_way
from _check import detailed as check, fails


def light(number, text, count):
    return {"number": number, "clue": {"text": text, "enumeration": str(count)}, "length": count}


# Rows AB, CDE, FG, each half a hexagon to the left of the one above.
RECORD = {"id": "book-9034", "number": 9034, "series": "book", "dimensions": {"cols": 3, "rows": 3}, "grid": ["o..", "...", "..o"],
          "board": {"shape": "hex", "third": "Up"},
          "source": {"url": "https://example.org", "acquiredBy": "tools/acquire_book.py", "acquiredOn": "2026-10-06"},
          "clues": {"across": [light(1, "First clue words", 2), light(3, "Second clue words", 3), light(4, "Third clue words", 2)],
                    "up": [light(3, "Fourth clue words", 2), light(4, "Fifth clue words", 3), light(5, "Sixth clue words", 2)],
                    "down": [light(1, "Seventh clue words", 3), light(2, "Eighth clue words", 2), light(3, "Ninth clue words", 2)]}}
FILL = {"across": ["AB", "CDE", "FG"], "up": ["CA", "FDB", "GE"], "down": ["ADG", "BE", "CF"]}


def flags_of(puzzle):
    flags = []
    for look in (puzzle_integrity.check_paths, puzzle_integrity.check_clue_groups):
        look(puzzle, flags)
    return [str(f) for f in flags] + puzzle_integrity.board_faults(puzzle)


check("the lists of such a record", clues_only.lists_of(RECORD) == ["across", "down", "up"], clues_only.lists_of(RECORD))
puzzle, by_id, problems = apply_solution.promote_clues_only(copy.deepcopy(RECORD), FILL)
check("filed", not problems, problems)
if problems:
    sys.exit(1)
ups = [e for e in puzzle["entries"] if "label" in e]
check("the third list is kept as down lights numbered after the last printed",
      [(groups.entry_id(e), e["label"], groups.cells(e)) for e in ups]
      == [("6-down", "3 Up", [(0, 1), (1, 0)]), ("7-down", "4 Up", [(0, 2), (1, 1), (2, 0)]), ("8-down", "5 Up", [(1, 2), (2, 1)])], ups)
check("each with its answer", [by_id[i] for i in ("6-down", "7-down", "8-down", "3-down", "3-across")] == ["CA", "FDB", "GE", "CF", "CDE"], by_id)
check("the lists as the page heads them", [g["heading"] for g in puzzle["clueGroups"]] == ["ACROSS", "UP", "DOWN"], puzzle["clueGroups"])
for e in puzzle["entries"]:
    e["solution"] = by_id[groups.entry_id(e)]
check("the checks pass", not flags_of(puzzle), flags_of(puzzle))
check("its number as printed", [third_way.printed_number(puzzle, e) for e in ups] == [3, 4, 5], ups)


def bad(change):
    other = copy.deepcopy(puzzle)
    change(other, {groups.entry_id(e): e for e in other["entries"]})
    return third_way.faults(other)


for name, change in (
        ("a light left out", lambda p, by: p["entries"].remove(by["7-down"])),
        ("a wrong printed number", lambda p, by: by["8-down"].update(label="4 Up")),
        ("a light cut short", lambda p, by: by["7-down"]["cells"].pop()),
        ("a number the page prints", lambda p, by: by["8-down"].update(number=5)),
        ("a square's number moved", lambda p, by: p["squareLabels"][0].reverse())):
    check(f"{name} is a fault", bad(change), name)
check("a board of two ways has none of it", not third_way.faults({**puzzle, "board": {"shape": "hex"}}), "")

for name, fill, record in (
        ("letters that do not cross", {**FILL, "up": ["CA", "FXB", "GE"]}, RECORD),
        ("a third list not given", {k: v for k, v in FILL.items() if k != "up"}, RECORD),
        ("clues not numbered as the grid is", FILL, {**RECORD, "clues": {**RECORD["clues"], "up": RECORD["clues"]["up"][1:]}}),
        ("a grid not given", FILL, {k: v for k, v in RECORD.items() if k != "grid"})):
    check(f"{name} is refused", apply_solution.promote_clues_only(copy.deepcopy(record), fill)[2], name)

check("tagged", {"three-ways", "shaped-grid"} <= set(puzzle_tags.tags(puzzle)), "")
told = "\n".join(solve_packet.solid_lines(puzzle))
check("a solver is told how it runs", "THREE WAYS" in told and "6-down is 3 Up" in told, told)
check("and nothing of it otherwise", not solve_packet.solid_lines({**puzzle, "board": {"shape": "hex"}}), "")
sys.exit(1 if fails else 0)
