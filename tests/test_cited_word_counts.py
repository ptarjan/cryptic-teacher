#!/usr/bin/env python3
"""A themed count that takes in the answer of the light its clue names (source_rows.cited_word; canberra-830329)."""
import sys

import _path  # puts tools/ on sys.path
from source_rows import cited_word, cited_word_lights, count_waived

fails = []


def check(name, ok):
    if not ok:
        fails.append(name)
        print("FAIL", name)


def entry(number, direction, length, text, enum):
    return {"number": number, "direction": direction, "length": length, "clue": {"text": text, "enumeration": enum}}


cells = {"9-across": 5, "5-across": 7}
check("named light's squares added", cited_word("Following 9 mental resources", "5-across", [12], cells) == (9, 12))
check("another total", cited_word("Following 9 mental resources", "5-across", [11], cells) is None)
check("no number", cited_word("Mental resources", "5-across", [12], cells) is None)

puzzle = {"id": "canberra-1", "entries": [
    entry(9, "across", 5, "Part of a gun", "5"),
    entry(5, "across", 7, "Following 9 mental resources", "5-2-5"),
    entry(21, "across", 4, "Following 9 a force", "5,4")]}
check("two clues naming it", cited_word_lights(puzzle) == {"5-across", "21-across"})
check("count waived", count_waived(puzzle, "5-across", [5, 2, 5], 7, 7))
check("other lights held", not count_waived(puzzle, "9-across", [6], 5, 5))
puzzle["entries"].pop()
check("one clue alone proves nothing", cited_word_lights(puzzle) == set())

sys.exit(1 if fails else 0)
