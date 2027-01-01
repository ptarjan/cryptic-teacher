#!/usr/bin/env python3
# Clues that the preamble calls redundant, their answers in no square, which ones for the solver to find (tools/stowaways.py).
#
#     python3 tests/test_stowaways.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import puzzle_integrity
import stowaways as S
from _check import fails, want_got_below as check

SAID = ("The clues are in order, across followed by down, and are of three types. The stowaways (type R) are without definition and are "
        "redundant, save that their solutions accord with the theme. On second reading, the solutions to these redundant clues (in order) "
        "yield the theme word (3). Non-redundant clues are of two types (an equal number of each). The unclued perimeter, read clockwise, "
        "and the unclued central row forms a quotation.")
# (the answer, its path or "" for one in no square, whether it is an anagram of what its clue defines)
LINES = (("STAR", "", False), ("CAT", "1,1 2,1 3,1", True), ("TEN", "1,3 2,3 3,3", False), ("PEAR", "", False),
         ("COT", "1,1 1,2 1,3", True), ("TON", "3,1 3,2 3,3", False), ("SNUG", "", False))
MARKED = [{"x": x, "y": y, "text": n} for n, x, y in (("1", 1, 1), ("2", 2, 1), ("3", 3, 1), ("4", 1, 3))]
NO_WORDS = "notEntered, but the preamble prints no words that say so (\"not for entry\")"


def page(lines=LINES, preamble=SAID):
    made = [{"clue": {"text": "Word"}, "solution": word, **({"path": path} if path else {"notEntered": True}),
             **({"alteration": {"from": word[::-1]}} if altered else {})} for word, path, altered in lines]
    made[0]["heading"] = "Clues"
    return {"id": "listener-9999", "preamble": preamble, "openGrid": {"ownNames": True}, "looseClues": True,
            "dimensions": {"cols": 5, "rows": 5}, "marked": MARKED, "entries": [], "offGrid": made}


def swapped(k, line):
    return page([line if i == k else one for i, one in enumerate(LINES)])


def refused(said, got):
    return any(said in why for why in got)


check("a page that fits its preamble", [], S.faults(page()))
check("its paths are priced", (True, None), (all(bits > 0 for bits in S.laid_bits(page())[0].values()), S.laid_bits(page())[1]))
check("its perimeter and central row have no clue", 5 * 4 - 4 + 3, len(S.unclued(page())))

# Which clues they are is the solver's to find.
blank = page()
blank["offGrid"] = [{"clue": {"text": "Word"}} for _ in LINES]
check("an unsolved page marks none", [], S.faults(blank))
blank["offGrid"][0]["notEntered"] = True
check("one marked before the answers is refused", True, refused("before the page is solved", S.faults(blank)))
fill = {f"{k}-offgrid": {"answer": word, **({"path": path} if path else {})} for k, (word, path, _) in enumerate(LINES, 1)}
S.mark(blank, fill)
check("the answers with no path mark theirs", [1, 4, 7], [k for k, item in enumerate(blank["offGrid"], 1) if item.get("notEntered")])

# What the preamble counts of them.
check("one too few", True, refused("2 clues have no place in the grid, and the preamble's theme word takes 3", S.faults(page(LINES[1:]))))
check("second letters that are no word", True, refused("no word", S.faults(swapped(0, ("SQAR", "", False)))))
check("types that are not equal", True, refused("1 of the 4 clues entered are altered", S.faults(swapped(1, ("CAT", "1,1 2,1 3,1", False)))))
check("a redundant one altered", True, refused("so it has no alteration", S.faults(swapped(0, ("STAR", "", True)))))

# Where the others go.
for what, line, k in (("start at a printed number", ("CAT", "0,1 1,1 2,1", True), 1), ("go straight along", ("CAT", "1,1 2,1 2,2", True), 1),
                      ("starts at 1, and the clue before it at 1", ("TEN", "1,1 2,1 3,1", False), 2)):
    got = S.laid_bits(swapped(k, line))
    check(f"refused: {what}", (None, True), (got[0], what in got[1]))

# The sentence, not the word: `redundant` of anything else leaves the old refusal standing.
check("the page's own sentence is taken", False, refused(NO_WORDS, puzzle_integrity.loose_faults(page())))
for other in ("In three clues a redundant letter is to be removed.", "Some bars are redundant.", "Three clues are redundant.",
              SAID.replace("save that their solutions accord with the theme", "and the rest are normal")):
    said = page(preamble=other)
    check(f"not such a page: {other[:45]}", (False, [], None, frozenset(), ""),
          (S.stated(said), S.faults(said), S.laid_bits(said), S.unclued(said), S.told(said)))
    check("  and its marks are refused", True, refused(NO_WORDS, puzzle_integrity.loose_faults(said)))

sys.exit(1 if fails else 0)
