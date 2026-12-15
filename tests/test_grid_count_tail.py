#!/usr/bin/env python3
# A linked answer's tail whose count the grid gave says nothing about the group.
#
#     python3 tests/test_grid_count_tail.py
#
# independent-6813's 26-across IDENTITY "(8,6)" runs on into 27-across CRISIS, whose "clue" read "August 2008"
# (the page's date) over the grid's own "(6)" (countFrom "grid"). check_length held that "(6)" against the whole
# answer's fourteen and refused the puzzle; the grid-length test already holds the tail to its cells. And the
# tail's stray words file as the pointer every other tail is (repair_fetched.pointer_tails). A tail that
# printed its own count (no countFrom) is still held to the group, and a head's wrong count still refuses.
import _path  # puts tools/ on sys.path
import copy

import puzzle_integrity
import repair_fetched

fails = 0


def check(name, got, want):
    global fails
    if got == want:
        print(f"  ok: {name}")
    else:
        fails += 1
        print(f"  FAIL: {name}\n    want {want!r}\n    got  {got!r}")


def entry(n, d, solution, text, enum=None, count_from=None, **more):
    clue = {"text": text, **({"enumeration": enum} if enum else {}), **({"countFrom": count_from} if count_from else {})}
    return {"number": n, "direction": d, "position": {"x": 0, "y": n}, "length": len(solution), "clue": clue,
            "solution": solution, **more}


puzzle = {"id": "independent-99999", "number": 99999, "series": "independent", "name": "Independent 99,999",
          "date": "2008-08-16", "dimensions": {"cols": 15, "rows": 15},
          "source": {"url": "https://example.com/i99999", "gridOrigin": "published",
                     "acquiredBy": "tools/file_archive_org_puzzles.py"},
          "entries": [
              entry(26, "across", "IDENTITY", "Part of personality, not once restricted (8,6)", "8,6",
                    group=["26-across", "27-across"]),
              entry(27, "across", "CRISIS", "August 2008", "6", count_from="grid"),
              entry(3, "down", "ABC", "Another clue", "3")]}


def lengths(p):
    flags = []
    puzzle_integrity.check_length(p, p["entries"], flags)
    return [f for f in flags if f[0] == "LENGTH"]


print("check_length")
check("a grid-counted tail is not held to the group", lengths(puzzle), [])
printed = copy.deepcopy(puzzle)
del printed["entries"][1]["clue"]["countFrom"]
check("a tail's own printed count under the head's whole count is still the defect",
      [f[2].split(":")[0] for f in lengths(printed)], ["26-across + 27-across"])
wrong = copy.deepcopy(puzzle)
wrong["entries"][0]["clue"]["enumeration"] = "8,7"
check("a head whose count is wrong is still refused", len(lengths(wrong)), 1)

print("pointer_tails")
mended = copy.deepcopy(puzzle)
check("the tail's stray words are the pointer", repair_fetched.pointer_tails(mended), [("27-across", "August 2008")])
check("filed as the pointer alone", mended["entries"][1]["clue"], {"text": "See 26"})
check("the head and the others are not touched", mended["entries"][0] == puzzle["entries"][0]
      and mended["entries"][2] == puzzle["entries"][2], True)
check("a tail with its own printed count is not touched", repair_fetched.pointer_tails(copy.deepcopy(printed)), [])
pointer = copy.deepcopy(puzzle)
pointer["entries"][1]["clue"]["text"] = "See 26"
check("a pointer already is one", repair_fetched.pointer_tails(pointer), [])
short = copy.deepcopy(puzzle)
short["entries"][0]["clue"]["enumeration"] = "8,4"
check("a head whose count does not fill the group leaves the tail's words", repair_fetched.pointer_tails(short), [])
selfy = copy.deepcopy(puzzle)
selfy["entries"][0]["selfClued"] = ["27-across"]
check("a selfClued tail is no pointer", repair_fetched.pointer_tails(selfy), [])
fixed, notes = repair_fetched.mechanical(copy.deepcopy(puzzle), repair_fetched.ARCHIVE_FILER)
check("mechanical makes it for an archive reading", fixed["entries"][1]["clue"], {"text": "See 26"})
check("and notes it", bool(notes), True)

print(f"grid_count_tail: {'all checks passed' if not fails else f'{fails} FAILED'}")
raise SystemExit(1 if fails else 0)
