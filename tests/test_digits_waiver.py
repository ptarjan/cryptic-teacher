#!/usr/bin/env python3
# Does `digits: true` waive the letters-only rule for a puzzle with digits in
# its grid, and only then?
#
#     python3 tests/test_digits_waiver.py
#
# `digits: true` lets solutions hold 0-9 beside A-Z everywhere the letters-only
# rule is enforced: the fetcher's is_grid_answer, the integrity check,
# apply_solution.normalise, and the app's squares, with or without a preamble.
# Without the flag a stray digit (an OCR l/1) is still refused; a numerical
# (listener-111) is unchanged.
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)
import source_rows
import apply_solution
import puzzle_integrity
from _check import got_want_below as same, fails


def entry(n, sol, x, y):
    return {"number": n, "direction": "across", "position": {"x": x, "y": y}, "length": len(sol),
            "clue": {"text": "Clue words here", "enumeration": str(len(sol))}, "solution": sol}


BASE = {"id": "themed-1", "number": 1, "title": "T", "date": "2026-01-01",
        "dimensions": {"cols": 3, "rows": 1},
        "source": {"publisher": "Test"}, "entries": [entry(1, "1ST", 0, 0)]}
PRE = "Where a square holds a numeral, enter it as a digit."


def with_(**kw):
    p = copy.deepcopy(BASE)
    p.update(kw)
    return p


def shape_flags(p):
    flags = []
    puzzle_integrity.check_digits(p, flags)
    shape = []
    puzzle_integrity.check_shape(p, __import__("datetime").date(2026, 6, 1), shape)
    return flags, [f for f in shape if "is not bare" in f[2]]


# The fetcher's rule
same("flag + preamble: digits allowed", source_rows.is_grid_answer("1ST", with_(digits=True, preamble=PRE)), True)
same("flag without preamble: digits allowed", source_rows.is_grid_answer("1ST", with_(digits=True)), True)
same("preamble without flag: refused", source_rows.is_grid_answer("1ST", with_(preamble=PRE)), False)
same("waiver still refuses punctuation", source_rows.is_grid_answer("1-ST", with_(digits=True, preamble=PRE)), False)
same("plain puzzle: letters", source_rows.is_grid_answer("FIRST", BASE), True)
same("numerical unchanged", source_rows.is_grid_answer("1048576", with_(numeric=True)), True)
same("numerical refuses letters", source_rows.is_grid_answer("1ST", with_(numeric=True, digits=True, preamble=PRE)), False)

# The integrity check
flags, bare = shape_flags(with_(digits=True, preamble=PRE))
same("waived puzzle: no digits flag, no bare-letters flag", (flags, bare), ([], []))
flags, bare = shape_flags(with_(preamble=PRE))
same("unflagged digit solution is flagged, naming the flag", len(bare) == 1 and "digits: true" in bare[0][2], True)
flags, _ = shape_flags(with_(digits=True))
same("flag with no preamble passes", flags, [])
stale = with_(digits=True, preamble=PRE, entries=[entry(1, "FIRST", 0, 0)], dimensions={"cols": 5, "rows": 1})
flags, _ = shape_flags(stale)
same("flag with no digit solution is stale", len(flags) == 1 and "drop the flag" in flags[0][2], True)
unsolved = with_(digits=True, preamble=PRE, entries=[{**entry(1, "FIRST", 0, 0), "solution": ""}],
                 dimensions={"cols": 5, "rows": 1})
same("an unsolved puzzle may be flagged ahead of its fill", shape_flags(unsolved)[0], [])
flags, _ = shape_flags(with_(digits=False, preamble=PRE))
same("digits is true or absent", len(flags) == 1, True)

# apply_solution
same("normalise keeps digits when waived", apply_solution.normalise("1st", False, True), "1ST")
same("normalise drops digits otherwise", apply_solution.normalise("1st"), "ST")
same("normalise numerical", apply_solution.normalise("16", True), "16")

# A numerical puzzle is untouched by the waiver (inline fixture: the fast tier has no puzzles/)
p = with_(id="listener-111", numeric=True, entries=[entry(1, "1048576", 0, 0)], dimensions={"cols": 7, "rows": 1})
flags = []
puzzle_integrity.check_digits(p, flags)
same("a numerical has no digits flag and passes", flags, [])
same("numerical solutions are still grid answers",
     all(source_rows.is_grid_answer(e["solution"], p) for e in p["entries"]), True)

# The schema knows the key
schema = json.load(open("tools/data/puzzle.schema.json"))
same("schema declares digits", schema["properties"]["digits"]["const"], True)

for extra, want in (({}, 1), ({"numeric": True}, 0)):
    flags = []
    puzzle_integrity.check_numeric({"id": "listener-99999", "entries": [{"solution": "72"}], **extra}, flags)
    same(f"a Listener of numbers needs numeric: true {extra}", len(flags), want)
flags = []
puzzle_integrity.check_numeric({"id": "listener-99999", "entries": [
    {"solution": "511", "alteration": {"from": "YAK", "steps": [{"op": "letterValue"}]}}]}, flags)
same("but not one whose words are entered as figures", flags, [])

# An unsolved numerical is known by its clues, before a hint run is sent it.
ALGEBRA = ["SOUL / SEWS \u2014 FOB", "TOO \u2014 T", "A\u00b2 + B", "DE \u2014 F", "PQ/R", "(A + B)C", "SU", "X + Y + Z"]
WORDED = ["prime; square \u2014 1d", "The square of another answer", "Multiple of 7", "Cube", "A prime number",
          "Sum of two squares", "1a reversed", "Factor of 3 down"]
JUMBLES = ["AEGNRST", "BDEILOR", "EHILNOT", "ACDEFIR", "GHINOTU", "AELMNPS", "CEIORTV", "DEGILNS"]
CRYPTIC = ["Sailor in square, one with a sum of money", "Number of people in prime condition (4)", "Cut 1 + 1",
           "River \u2014 French one", "Cold drink left at home", "Bird has power to fly", "Second half of show", "Eat a digit"]


def sums_flags(texts, pid="listener-99999", solution="", **extra):
    out = []
    puzzle_integrity.check_numeric({"id": pid, "entries": [
        {"number": n, "direction": "across", "clue": {"text": t}, **({"solution": solution} if solution else {})}
        for n, t in enumerate(texts, 1)], **extra}, out)
    return len(out)


same("algebra is a numerical", sums_flags(ALGEBRA), 1)
same("so are named relations between numbers", sums_flags(WORDED), 1)
same("the flag answers it", sums_flags(ALGEBRA, numeric=True), 0)
same("jumbled letters are not sums", sums_flags(JUMBLES), 0)
same("cryptic clues that name numbers are not", sums_flags(CRYPTIC), 0)
same("nor clues whose filed answers are words", sums_flags(ALGEBRA, solution="WORD"), 0)
same("seven clues are too few to say", sums_flags(ALGEBRA[:7]), 0)
same("another series is not measured, so not refused", sums_flags(ALGEBRA, pid="cryptic-99999"), 0)

# Figures above nine in a numerical (`highFigures`), on the preamble's own words.
HEX = {"preamble": "Entries are distinct hexadecimal values (a digit being any of 0-9 or A-F).", "numeric": True,
       "highFigures": "A-F", "entries": [entry(1, "1AF", 0, 0)]}
TEN = {"preamble": "The eleven unchecked figures comprise two each of 1, 8 and X.", "numeric": True,
       "highFigures": "X", "entries": [entry(1, "1X8", 0, 0)]}


def high_flags(base, **kw):
    out = []
    puzzle_integrity.check_high_figures(with_(**{**base, **kw}), out)
    return len(out)


for base, held, other in ((HEX, "1AF", "1X8"), (TEN, "1X8", "1AF")):
    same(f"{held}: the words allow it", high_flags(base), 0)
    same(f"{held} is as the grid holds it", source_rows.is_grid_answer(held, with_(**base)), True)
    same(f"{other} is not", source_rows.is_grid_answer(other, with_(**base)), False)
    same(f"{held} is kept whole", apply_solution.as_held(with_(**base), held.lower()), held)
    same("refused without the words", high_flags(base, preamble="Every entry is a number."), 1)
    same("refused outside a numerical", high_flags(base, numeric=False), 1)
    same("refused where no answer holds one", high_flags(base, entries=[entry(1, "123", 0, 0)]), 1)
    same("not while unsolved", high_flags(base, entries=[{**entry(1, "123", 0, 0), "solution": ""}]), 0)
    same("refused beside squares of two digits", high_flags(base, squaresHold="two digits"), 1)
same("the other kind is refused", high_flags(HEX, highFigures="X"), 1)
same("so is a kind unknown", high_flags(HEX, highFigures="A-Q"), 1)
same("so are all letters where the words give none", high_flags(HEX, highFigures="A-Z"), 1)
same("a clue's letter among the digits is allowed where the words enter it", high_flags(
    {**HEX, "preamble": "The clue letter must be entered in the correct grey cell.", "highFigures": "A-Z", "entries": [entry(1, "1T4", 0, 0)]}), 0)
same("a plain numerical takes no letter", source_rows.is_grid_answer("1AF", with_(numeric=True)), False)
same("the app adds them to a square's digits",
     'isNumeric() ? "0-9" + highFigures() :' in open("web/app/text.js").read(), True)

# The app takes digits only under the same condition
APP_RULE = """
const src = require("./tools/app_src.js").read(".");
const line = src.match(/^ *const hasDigits = .*$/m)[0];
const S = {};
const hasDigits = new Function("S", line + " return hasDigits;")(S);
const open = [null, {}, { digits: true }, { preamble: "x" }, { digits: "yes", preamble: "x" }, { digits: true, preamble: "x" }];
console.log(JSON.stringify(open.map((p) => { S.P = p; return hasDigits(); })));
"""
same("the app's hasDigits needs the flag",
     json.loads(subprocess.run(["node", "-e", APP_RULE], capture_output=True, check=True, text=True).stdout),
     [False, False, True, False, False, True])
same("answer box uses squareChars", "squareChars(box.value)" in open("web/app/clues.js").read(), True)

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
