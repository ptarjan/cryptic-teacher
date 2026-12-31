#!/usr/bin/env python3
"""A page of hexameters cut in feet (`openGrid` way `feet`), on Listener 3320: its answers scan through the grid, and one change breaks
each check."""
import copy
import json

import _path  # puts tools/ on sys.path
import hexameters
import open_grid
import puzzle_paths
import puzzle_schema
from _check import fails
from _check import want_got_args as check

PAGE = json.loads(puzzle_paths.find("listener-3320").read_text(encoding="utf-8"))


def told(change):
    """The faults of the page once `change` is made to it."""
    puzzle = copy.deepcopy(PAGE)
    change(puzzle)
    return hexameters.faults(puzzle)


def one(what, want, change):
    got = told(change)
    check(what, True, len(got) == 1 and want in got[0])


def unsolve(puzzle):
    for part in (*puzzle["entries"], *puzzle["offGrid"]):
        part.pop("solution", None)


def respell(puzzle, old, new):
    next(item for item in puzzle["offGrid"] if item["solution"] == old)["solution"] = new


check("the page's answers scan through its grid", [], hexameters.faults(PAGE))
check("an unsolved page is good", [], told(unsolve))
one("a preamble that says nothing of feet", "does not cut its lines in feet", lambda p: p.update(preamble="Ghost of CATO."))
one("letters elided that the preamble does not name", "does not name OTTO", lambda p: p["openGrid"].update(elided="OTTO"))
one("a count that is one too long", "the counts come to 293", lambda p: p["offGrid"][0]["clue"].update(enumeration="7"))
one("labels out of turn", "not labelled", lambda p: p["offGrid"][2].update(label="3 (a)"))
one("an answer of another letter", "is not the next six feet", lambda p: respell(p, "TOGA", "TOGE"))
one("two rows the other way about", "is not the next six feet", lambda p: p["entries"][0].update(solution=p["entries"][0]["solution"][::-1]))
one("a printed number elsewhere", "does not begin where the page prints", lambda p: p["marked"][1].update(x=8))
check("a word ends after the first letter of the third foot or the fourth", (True, False), tuple(
    bool(hexameters._scanned(words, ["ABC", "DEF", "GHI", "MNO"], ["KL", "PQ"], (0, 0, ()), hexameters.Counter()))
    for words in (["ABCDEFG", "HIKLMNOPQ"], ["ABCDEFGH", "IKLMNOPQ"])))

check("`elided` is of a page of feet alone", True, any("`elided` is of a `feet` page" in f for f in open_grid.faults(
    {**PAGE, "openGrid": {"way": "either", "elided": "CATO"}})))
check("the schema takes the page", [], puzzle_schema.validate(PAGE))
raise SystemExit(1 if fails else 0)
