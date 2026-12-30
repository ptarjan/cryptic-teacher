#!/usr/bin/env python3
# A page that leaves the solver to find one way to enter every square, clash or none (Listener 3623): the plain answers have to
# prove it, and each entry is then filed as it goes in (tools/entry_method.py). The grid is made up.
#
#     python3 tests/test_entry_method.py
import _path  # puts tools/ on sys.path
import copy
import sys

import apply_solution
import entry_method
import preamble_grants
import puzzle_integrity
import read_preamble
from _check import detailed_got as check, fails

SAYS = "Solvers need to discover a consistent method of entry for each square in the grid, whether or not there is an apparent conflict. Four entries are unclued."
ROWS = ["STOAT", "HAZEL", "ARENA", "ROBIN", "PLANE"]
#: The squares where the down answer has the letter whose place makes 26 with the across one's.
MIRRORED = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 1), (0, 4), (3, 0)]


def downs(change):
    return ["".join(change.get((x, y), ROWS[y][x]) for y in range(5)) for x in range(5)]


def page(preamble=SAYS):
    return {"id": "listener-1", "preamble": preamble, "dimensions": {"cols": 5, "rows": 5}, "entries": [
        {"number": i + 1, "direction": way, "position": {"x": 0, "y": i} if way == "across" else {"x": i, "y": 0}, "length": 5,
         "clue": {"text": "A clue"}} for way in ("across", "down") for i in range(5)]}


def fill(change):
    return {**{f"{i + 1}-across": {"answer": w, "definition": "A clue"} for i, w in enumerate(ROWS)},
            **{f"{i + 1}-down": {"answer": w, "definition": "A clue"} for i, w in enumerate(downs(change))}}


def solved(given):
    out = page()
    for e in out["entries"]:
        v = given[f"{e['number']}-{e['direction']}"]
        e["solution"] = v["answer"]
        if v.get("from"):
            e["alteration"] = {"from": v["from"], "steps": [{"op": "substitution"}]}
    return out


check("a letter goes in as its place squared, less the 26s", entry_method.squared("BERKELEY") == "DYLQYNYA", entry_method.squared("BERKELEY"))
check("... two of them alike, but for M and Z", all(entry_method.squared(c) == entry_method.squared(entry_method.mirrored(c)) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
      and len(set(map(entry_method.squared, "ABCDEFGHIJKLMNOPQRSTUVWXYZ"))) == 14)
right = {at: entry_method.mirrored(ROWS[at[1]][at[0]]) for at in MIRRORED}
got, why = entry_method.enciphered(page(), fill(right), apply_solution.normalise)
check("plain answers whose clashes all fit are filed as they go in", not why and got["1-across"] == {"answer": "WJQAJ", "definition": "A clue", "from": "STOAT"}, (why, got["1-across"]))
entered, defs = apply_solution.split_fill(got)
cells, crossings, wrong = apply_solution.check_fill(page(), entered)
check("... and then every crossing agrees", crossings == 25 and not wrong, wrong)
check("... and the file stands", not entry_method.faults(solved(got)), entry_method.faults(solved(got)))
for what, change, says in (
        ("one clash of another pair", {**right, (4, 4): "D"}, "cell (4, 4): 5-across=E, 5-down=D"),
        ("a grid with no clash", {}, "clash at 0 crossings, too few"),
        ("five clashes", dict(list(right.items())[:5]), "clash at 5 crossings, too few")):
    same, why = entry_method.enciphered(page(), fill(change), apply_solution.normalise)
    check(f"{what} proves no method, and the fill is left as it is", says in str(why) and same == fill(change), why)
short = fill(right)
del short["3-down"]
check("nor does a fill with an answer missing", "3-down is not 5 letters" in str(entry_method.enciphered(page(), short, apply_solution.normalise)[1]), "")
check("another page's clashes are no business of this", entry_method.enciphered(page("Where letters clash, enter both."), fill(right), apply_solution.normalise) == (fill(right), []), "")

# A file, or a fill that gives each `from` itself, is held to the method.
for what, edit in (("an answer entered plain", lambda e: e.update(solution="STOAT", alteration={"from": "STOAT"})),
                   ("one entered by another cipher", lambda e: e.update(solution="HGLAG")), ("one changed after", lambda e: e.update(solution="WJQAK"))):
    p = solved(got)
    edit(p["entries"][0])
    flags = []
    puzzle_integrity.check_alterations(p, flags)
    check(f"{what} is refused", any("by the page's one method of entry it goes in as WJQAJ" in f[2] for f in flags), flags)

# No crossing tells G from S here, so an answer no list has is asked about when its other reading is a word.
check("a word's other reading is asked about", "HEIDS" in entry_method.rivals("HEIDG", {"HEIDS", "HEIDI"}) and entry_method.rivals("HEIDG", {"HEIDI"}) == [], "")
check("... by the solve's checks", "is entered just as it is" in str(apply_solution.check_method({"1-across": "STOAG", "2-across": "GTOAT"})), "")
check("... and it stands with notListed", not apply_solution.check_method({"2-across": "GTOAT"}, {"2-across": "STOAT"}), "")
check("... as a listed one does", not apply_solution.check_method({"1-across": "STOAT"}), "")

# Each square is one letter, so no reading grants squares of several.
FULL = {"grants": ["fullSquares"], "words": "a consistent method of entry for each square in the grid, whether or not there is an apparent conflict"}
check("a grant of full squares is refused", any("one method of entry" in w for w in preamble_grants.problems({**page(), "preambleGrants": [FULL]})), "")
check("... and dropped from a fresh reading", read_preamble.ask(page(), lambda prompt: {"grants": [copy.deepcopy(FULL)]})["preambleGrants"] == [], "")

sys.exit(1 if fails else 0)
