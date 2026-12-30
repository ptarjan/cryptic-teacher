#!/usr/bin/env python3
"""A page that says only that its entry method affects squares, every one of them checked (Listener 3994, whose theme turns out to
be two letters to a square): code reads the grant from those words, and a fill proves the squares when its answers can be cut in no
other way. The grid here is four rows and four columns of made letters."""
import _path  # puts tools/ on sys.path
import enumeration
import full_squares
import preamble_grants
from _check import want_got_args as check, fails

SAYS = "The entry method for many answers exhibits the theme: affected cells (all of which are checked) must be highlighted."
#: What each square holds; no letter stands twice but those said to below.
GRID = [["A", "BC", "D", "EF"], ["GH", "I", "JK", "L"], ["M", "NO", "P", "QR"], ["ST", "U", "VW", "X"]]


def read(says, grants=()):
    return preamble_grants.with_squares_read({"preamble": says}, list(grants))


check("the words make the grant", [["fullSquares"]], [g["grants"] for g in read(SAYS)])
check("... verbatim, beside the reader's others and in place of its own", [["noDefinition"], ["fullSquares"]],
      [g["grants"] for g in read(SAYS, [{"grants": ["fullSquares"], "words": "x"}, {"grants": ["noDefinition"], "words": "y"}])])
check("so said in other words", 1, len(read("Solvers must find the method of entry; the affected squares, all checked, are to be shaded.")))
for says in ["The method of entry must be deduced, with the correct orientation determined by the wordplay in certain clues.",
             "The entry method for many answers exhibits the theme: affected cells must be highlighted.",
             "All cells affected by these changes are filled in a particular, consistent manner."]:
    check(f"no grant: {says[:50]}", [], read(says))


def proved(grid=GRID, change=None, wide=4, says=SAYS):
    """(how many squares worked_out files, why it files none)."""
    entries = [{"number": n + 1, "direction": way, "length": wide, "clue": {"text": "x"},
                "position": {"x": 0, "y": n} if way == "across" else {"x": n, "y": 0}}
               for way in ("across", "down") for n in range(4 if way == "across" else wide)]
    laid = {**{f"{n + 1}-across": list(row[:wide]) for n, row in enumerate(grid)},
            **{f"{n + 1}-down": [row[n] for row in grid] for n in range(wide)}, **(change or {})}
    p = {"preamble": says, "preambleGrants": read(says), "fullSquares": [], "entries": entries}
    got, why = full_squares.worked_out(p, laid)
    return len(got), why


def refused(name, got, says):
    check(f"refused: {name}", (0, True), (got[0], says in str(got[1])) if got[1] else got)


check("answers that can be cut in one way alone prove their squares", (8, None), proved())
refused("a clash", proved(change={"1-across": ["A", "BC", "D", "EG"]}), "speaks of no clash")
#: B and C alike in the two rows and columns where they meet: either square of the pair may be the full one.
refused("answers that can be cut another way",
        proved([["A", "ZZ", "Z", "EF"], ["GH", "Z", "ZZ", "L"], ["M", "NO", "P", "QR"], ["ST", "U", "VW", "X"]]), "more ways than one, at cells")
refused("a few squares only", proved([["A", "BC", "D", "E"], ["GH", "I", "J", "L"], ["M", "N", "P", "Q"], ["S", "U", "V", "X"]]), "too few")
short = {"preamble": SAYS, "preambleGrants": read(SAYS), "fullSquares": [], "entries": [
    {"number": 1, "direction": "across", "length": 2, "clue": {"text": "x"}, "position": {"x": 0, "y": 0}},
    {"number": 1, "direction": "down", "length": 2, "clue": {"text": "x"}, "position": {"x": 0, "y": 0}}]}
got, why = full_squares.worked_out(short, {"1-across": ["A", "BC"], "1-down": ["A", "D"]})
refused("a full square nothing crosses", (len(got), why), "no answer crosses there")

# A page with no counts of letters ends its clues with "(three words)", which is no word after the definition.
check("a note of words alone is no part of the clue", ["Ready to take", "Ready to take", "A clue of (three words) in it", "Tail (of words)"],
      list(map(enumeration.unworded, ["Ready to take (three words)", "Ready to take (2 words).", "A clue of (three words) in it", "Tail (of words)"])))

if fails:
    raise SystemExit(len(fails))
print("all shown-square checks passed")
