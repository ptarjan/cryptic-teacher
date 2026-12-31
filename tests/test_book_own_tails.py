#!/usr/bin/env python3
# A linked answer whose other light has a clue of its own: the page's number "2, 31" links them (book-9029).
#
#     python3 tests/test_book_own_tails.py
import copy

import _path  # puts tools/ on sys.path
import clues_only
from _check import silent_noted_got_want as check, fails as failed

GRID = ["...", ".#.", "..."]


def light(text, count, **more):
    return {"clue": {"text": text, "enumeration": count}, "length": 3, **more}


RECORD = {"id": "book-9029", "number": 9029, "series": "book", "grid": GRID,
          "clues": {"across": [light("First clue words", "3"), light("Third clue words", "3")],
                    "down": [light("Head of the pair", "2,4", group=["1-down", "2-down"]),
                             light("A clue of its own", "3")]}}
ANSWERS = {"across": ["CAT", "BEN"], "down": ["COB", "TIN"]}


def built(record):
    puzzle, problems = clues_only._book_build(record, ANSWERS, 10_000)
    return {(e["number"], e["direction"]): e for e in (puzzle or {}).get("entries", ())}, problems


entries, problems = built(RECORD)
check("built", problems, [])
head, tail = entries.get((1, "down"), {}), entries.get((2, "down"), {})
check("the head holds the group", (head.get("group"), head.get("selfClued"), head.get("clue", {}).get("enumeration")),
      (["1-down", "2-down"], ["2-down"], "2,4"))
check("the tail keeps its own clue and count", (tail.get("group"), tail.get("clue", {}).get("text"),
                                                tail.get("clue", {}).get("enumeration")), (None, "A clue of its own", "3"))

wrong = copy.deepcopy(RECORD)
wrong["clues"]["down"][0]["group"] = ["1-down", "5-down"]
check("a light the grid lacks is refused", (built(wrong)[0], len(built(wrong)[1])), ({}, 1))
wrong["clues"]["down"][0]["group"] = ["2-down", "1-down"]
check("a group that starts elsewhere is refused", (built(wrong)[0], len(built(wrong)[1])), ({}, 1))
wrong = copy.deepcopy(RECORD)
wrong["clues"]["down"][0]["clue"]["enumeration"] = "2,5"
check("a count the lights do not hold is refused", (built(wrong)[0], len(built(wrong)[1])), ({}, 1))
# Two lights that share an answer in mid word: NINES + IDES is "nine sides (4,5)" (book-9015), COB + TIN here "cobt in (4,2)".
SPLIT = {"id": "book-9015", "number": 9015, "series": "book", "grid": GRID,
         "clues": {"across": [light("First clue words", "3"), light("Third clue words", "3")],
                   "down": [{**light("Head of the pair", "4,2"), "length": 4}, {"clue": {"text": "See 1"}, "length": 2}]}}


def shares(mid_word):
    return [given["down"] for _, given, _ in clues_only.linked_sharings(SPLIT, ANSWERS, mid_word)]


check("lengths read off the count break it at a word", shares(False), [["COBT", "IN"]])
check("the answers' own shares are a way where asked", shares(True), [["COBT", "IN"], ["COB", "TIN"]])
entries, problems = built(SPLIT)
check("the grid holds those alone", (problems, [entries.get((n, "down"), {}).get("length") for n in (1, 2)],
                                     entries.get((1, "down"), {}).get("group")), ([], [3, 3], ["1-down", "2-down"]))
SPLIT["clues"]["down"][0].update(light("Head of the pair", "3,3"))
SPLIT["clues"]["down"][1]["length"] = 3
check("shares at a word's end are no second way", shares(True), [["COB", "TIN"]])
SPLIT["clues"]["down"][0]["clue"]["enumeration"] = "4,3"
check("a count they do not fill takes none", shares(True), [])
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
