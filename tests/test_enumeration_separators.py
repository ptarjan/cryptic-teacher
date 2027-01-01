#!/usr/bin/env python3
# Do word breaks read off a clue's printed enumeration land where the paper puts them?
#
#     python3 tests/test_enumeration_separators.py
#
# Metro and the Private Eye ship clue text but no word breaks, so
# puzzle_io.enumeration_separators() reads "(5,4)" off the clue. Without it
# every phrase there is one word to the grid, the letter strip and the scorer.
# An apostrophe is an "'" mark, never a "," (puzzle_integrity.check_apostrophes).
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sys

import _path  # puts tools/ on sys.path
from puzzle_io import enumeration_separators
import enumeration
from _check import got_want_colon as check, fails


def seps(*entries):
    es = [{**e, "clue": enumeration.clue(e["clue"])} for e in entries]
    enumeration_separators(es)
    return [e["clue"].get("separators") for e in es]


check("a phrase in one light", seps({"number": 1, "direction": "across", "length": 9, "clue": "Foo bar (5,4)"}),
      [[{"at": 5, "mark": ","}]])
check("hyphens and commas together",
      seps({"number": 1, "direction": "across", "length": 13, "clue": "Q (5-2-3,3)"}), [[{"at": 5, "mark": "-"}, {"at": 7, "mark": "-"}, {"at": 10, "mark": ","}]])
check("a single word gets none", seps({"number": 1, "direction": "across", "length": 5, "clue": "Q (5)"}), [None])
check("an apostrophe is its own mark", seps({"number": 1, "direction": "across", "length": 5, "clue": "Q (1'4)"}),
      [[{"at": 1, "mark": "'"}]])
check("an apostrophe beside a word break",
      seps({"number": 1, "direction": "across", "length": 15, "clue": "Q (6,1'8)"}),
      [[{"at": 6, "mark": ","}, {"at": 7, "mark": "'"}]])
check("a total that fits nothing is left alone",
      seps({"number": 1, "direction": "across", "length": 6, "clue": "Q (3,4)"}), [None])
check("a clue with no enumeration is left alone",
      seps({"number": 1, "direction": "across", "length": 6, "clue": "Q"}), [None])
check("a group's enumeration is split across its lights",
      seps({"number": 1, "direction": "across", "length": 7, "clue": "Q (4,3,5)", "group": ["1-across", "2-across"]},
           {"number": 2, "direction": "across", "length": 5, "clue": "See 1"}),
      [[{"at": 4, "mark": ","}, {"at": 7, "mark": ","}], None])
check("a continuation printing the whole answer's count splits nothing",
      seps({"number": 9, "direction": "across", "length": 4, "clue": "x", "group": ["9-across", "8-across"]},
           {"number": 8, "direction": "across", "length": 4, "clue": "Q (3,5)"}),
      [None, None])
check("a group head whose own light is the phrase",
      seps({"number": 1, "direction": "across", "length": 10, "clue": "Q (7,3)", "group": ["1-across", "2-across"]},
           {"number": 2, "direction": "across", "length": 4, "clue": "(see 1) (4)"}),
      [[{"at": 7, "mark": ","}], None])
es = [{"number": 1, "direction": "across", "length": 9, "clue": {"text": "Q", "enumeration": "5,4", "italics": [{"at": 0, "length": 1}]},
       "solution": "ABCDEFGHI"}]
enumeration_separators(es)
check("written inside the clue, between its enumeration and its italics",
      list(es[0]["clue"]), ["text", "enumeration", "separators", "italics"])
es = [{"number": 1, "direction": "across", "length": 9, "clue": {"text": "Q", "enumeration": "5,4"}, "solution": "ABCDEFGHI"}]
enumeration_separators(es)
check("the entry's own keys are untouched", list(es[0]), ["number", "direction", "length", "clue", "solution"])

# Every writer's path to an apostrophe mark, and the integrity check that
# refuses a write where one is missing.
from puzzle_io import separators
from normalise_linked_enumerations import enumeration_parts, format_parts
import puzzle_integrity

check("separators() over a curly apostrophe", separators("6,1\u20198", [15]),
      [[{"at": 6, "mark": ","}, {"at": 7, "mark": "'"}]])
check("separators() splits an apostrophe across a group", separators("2,5,1'6", [7, 7]),
      [[{"at": 2, "mark": ","}, {"at": 7, "mark": ","}], [{"at": 1, "mark": "'"}]])
check("enumeration_parts keeps the apostrophe", enumeration_parts("6-1'8"), [(6, "-"), (1, "'"), (8, "")])
check("format_parts writes it back", format_parts(enumeration_parts("1'3-1-4")), "1'3-1-4")


def apostrophe_flags(*entries):
    flags = []
    puzzle_integrity.check_apostrophes({"id": "t", "entries": [
        {"number": n, "direction": d, "length": ln, "clue": c, **({"group": g} if g else {})}
        for n, d, ln, c, g in entries]}, flags)
    return [what for _, _, what in flags]


bad = (10, "across", 15, {"text": "Q", "enumeration": "6,1'8",
                          "separators": [{"at": 6, "mark": ","}, {"at": 7, "mark": ","}]}, None)
check("a comma where the enumeration prints an apostrophe is flagged", apostrophe_flags(bad),
      ["10-across: enumeration (6,1'8) prints an apostrophe at 10-across at 7; separators "
       "mark \"'\" at none and a break at 10-across at 7"])
check("the apostrophe mark passes", apostrophe_flags(
    (10, "across", 15, {"text": "Q", "enumeration": "6,1'8",
                        "separators": [{"at": 6, "mark": ","}, {"at": 7, "mark": "'"}]}, None)), [])
check("an apostrophe mark the enumeration does not print is flagged", len(apostrophe_flags(
    (1, "across", 6, {"text": "Q", "enumeration": "6", "separators": [{"at": 1, "mark": "'"}]}, None))), 1)
check("a group's apostrophe on its second light passes", apostrophe_flags(
    (9, "down", 7, {"text": "Q", "enumeration": "2,5,1'6", "separators": [{"at": 2, "mark": ","}, {"at": 7, "mark": ","}]},
     ["9-down", "13-down"]),
    (13, "down", 7, {"text": "See 9", "separators": [{"at": 1, "mark": "'"}]}, None)), [])
import json
real = json.load(open("puzzles/sundaytough/2024/sundaytough-107.json"))
for e in real["entries"]:
    if e["clue"].get("enumeration") == "6,1'8":
        e["clue"]["separators"] = bad[3]["separators"]
try:
    puzzle_integrity.refuse_bad_write(real)
    refused = ""
except ValueError as e:
    refused = str(e)
check("the write gate refuses it", "APOSTROPHE 10-across" in refused, True)

# A dash printed directly after a comma, nation-274's "(4, 3, 4, 3, 6,\u20143, 5, 6, 6, 8, 5)", is stored "6,-3": the comma
# is the word break, and no other doubled mark is a count.
import re
import annotation
import cross_validate
import puzzle_schema
from fetch_observer import clue_separators

NATION_274 = "4,3,4,3,6,-3,5,6,6,8,5"
PATTERNS = [puzzle_schema.SCHEMA["$defs"]["clue"]["properties"]["enumeration"]["pattern"], enumeration.FORM.pattern]
check("the long dash is read off the printed line",
      enumeration.split("Words (4, 3, 4, 3, 6,\u20143, 5, 6, 6, 8, 5)"), ("Words", NATION_274))
check("its counts add up", (enumeration.counts(NATION_274), sum(enumeration.counts(NATION_274))),
      ([4, 3, 4, 3, 6, 3, 5, 6, 6, 8, 5], 53))
check("the schema and the stored form take it", [bool(re.fullmatch(p, NATION_274)) for p in PATTERNS], [True, True])
check("a plus between the lights of a linked clue is stored as printed", [bool(re.fullmatch(p, "7+7")) for p in PATTERNS], [True, True])
for doubled in ("6--3", "6-,3", "6,,3", "6,.3", "6,--3", "6.-3", "6;-3", "6+-3", "6++3", "6'-3", ",-3", "6,-"):
    check(f"{doubled} is still refused", [bool(re.fullmatch(p, doubled)) for p in PATTERNS], [False, False])
    check(f"{doubled} is no typed clue's count", bool(enumeration.COUNT.fullmatch(f"({doubled})")), False)
check("separators() takes the comma alone", separators(NATION_274, [14, 6, 3, 30]),
      [[{"at": 4, "mark": ","}, {"at": 7, "mark": ","}, {"at": 11, "mark": ","}, {"at": 14, "mark": ","}],
       [{"at": 6, "mark": ","}], [{"at": 3, "mark": ","}],
       [{"at": 5, "mark": ","}, {"at": 11, "mark": ","}, {"at": 17, "mark": ","}, {"at": 25, "mark": ","}]])
check("and so a light of its own", seps({"number": 1, "direction": "across", "length": 9, "clue": "Q (6,\u20143)"}),
      [[{"at": 6, "mark": ","}]])
check("the other readers of a count", (enumeration_parts("6,-3"), clue_separators("6,-3", 9), annotation._enum_marks("6,-3"),
                                       cross_validate.norm_enum("6,-3")),
      ([(6, ","), (3, "")], [{"at": 6, "mark": ","}], ({6: " "}, 9), "6,3"))


def schema_refuses(mark):
    """Whether the write gate refuses, for its form, a filed clue's count with `mark` in place of its comma."""
    puzzle = json.load(open("puzzles/sundaytough/2024/sundaytough-107.json"))
    clue = next(e["clue"] for e in puzzle["entries"] if re.fullmatch(r"\d+,\d+", e["clue"].get("enumeration") or ""))
    clue["enumeration"] = clue["enumeration"].replace(",", mark)
    try:
        puzzle_integrity.refuse_bad_write(puzzle)
    except ValueError as err:
        return "SCHEMA" in str(err)
    return False


check("the write gate takes a dash after a comma and no other doubled mark",
      [schema_refuses(mark) for mark in (",", ",-", "--", "-,")], [False, False, True, True])

# A count of words in a figure, "(7, 2 words)", reads like the spelled-out one.
check("worded reads a figure for the word count",
      (enumeration.worded("Beast (7, 2 words)"), enumeration.worded("Beast (6, 3 words)"),
       enumeration.worded("Beast (7, two words)"), enumeration.worded("Beast (7, 9 words)")),
      ((7, 2), (6, 3), (7, 2), None))
check("a figure count fits the answer's words",
      (enumeration.fits_worded((7, 2), [(3, ","), (4, "")]), enumeration.fits_worded((6, 3), [(3, ","), (3, "")])),
      (True, False))

print(f"FAILED: {len(fails)}" if fails else "all ok")
sys.exit(1 if fails else 0)
