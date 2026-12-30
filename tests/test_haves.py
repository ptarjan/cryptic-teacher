#!/usr/bin/env python3
"""A page that counts the answers holding a group of letters which takes one square (Listener 1599, "A Thorny Problem": TH, as a thorn)
gets its `fullSquares` from those words, and a fill proves them by that count (full_squares._haves_unproved). The grid is made up."""
import sys

import _path  # puts tools/ on sys.path
import full_squares
import preamble_grants
from _check import got_want_below as same, fails
from groups import entry_id

SAYS = "The lights are shared among 2 ‘haves’ and 2 ‘have-nots’; the solver must make the necessary adjustment to a ‘have’ before entering it."
WORDS = "2 ‘haves’ and 2 ‘have-nots’; the solver must make the necessary adjustment to a ‘have’ before entering"
GOOD = {"1-across": "TH/O", "2-across": "E/N", "1-down": "TH/E", "2-down": "O/N"}
ENTRIES = [{"number": n, "direction": way, "position": {"x": 0, "y": n - 1} if way == "across" else {"x": n - 1, "y": 0}, "length": 2,
            "clue": {"text": "A clue"}} for way in ("across", "down") for n in (1, 2)]


def page(says=SAYS, solved=None, squares=()):
    p = {"id": "listener-99999", "preamble": says, "entries": [
        {**e, **({"solution": solved[entry_id(e)].replace("/", ""), "split": solved[entry_id(e)]} if solved else {})} for e in ENTRIES]}
    return {**p, "fullSquares": list(squares), "preambleGrants": preamble_grants.with_squares_read(p, [])}


def why(says=SAYS, **changed):
    fill = {**GOOD, **{k.replace("_", "-"): v for k, v in changed.items()}}
    return full_squares.worked_out(page(says), {eid: v.split("/") for eid, v in fill.items()}, set(fill))


THORN = [{"x": 0, "y": 0, "holds": "TH"}]
same("the words are the grant", page()["preambleGrants"], [{"grants": ["fullSquares"], "words": WORDS}])
same("and it is sound", preamble_grants.problems(page()), [])
same("a page that says less has none", page("The solver must adjust 2 haves.")["preambleGrants"], [])
same("the count proves the squares", why(), (THORN, None))
three = SAYS.replace("2 ‘haves’ and 2", "3 ‘haves’ and 1")
same("another count does not", why(three), ([], "2 answers have TH and 2 have not, and the preamble says 3 and 1"))
same("nor a crossing that disagrees", why(**{"2_down": "O/M"})[1], "cell (1, 1) takes N and M")
same("nor a second group", why(**{"2_across": "E/NG", "2_down": "O/NG"})[1],
     "the haves put NG and TH in a square, and the preamble speaks of one adjustment")
long = {**GOOD, "2-across": "T/H"}
same("nor the same group in two squares", full_squares._haves_unproved(page(), {k: v.split("/") for k, v in long.items()}, {}),
     "2-across has TH in two squares, where another answer has it in one")
filled = [p for p in full_squares.problems(page(solved=GOOD, squares=THORN)) if "haves" in p or "have not" in p]
same("the filed puzzle is held to the count", (filled, [p for p in full_squares.problems(page(three, GOOD, THORN)) if "have not" in p] != []), ([], True))

# Listener 4150's clashes are battles: words that say only that there are some grant nothing, whatever the reader takes them for.
for words, kept in (("two protagonists have been wound up and there are clashes", False), ("There are clashes of letters to resolve", True),
                    ("In cells where answers clash", True), ("Across and down lights don't always quite agree", True)):
    read = [{"grants": ["fullSquares"], "words": words}]
    same(f"a grant on {words!r}", preamble_grants.with_squares_read({"preamble": f"{words}.", "entries": []}, read), read if kept else [])
same("the other grants of such a reading stay", preamble_grants.with_squares_read({"preamble": "There are clashes."}, [
    {"grants": ["noDefinition"], "words": "There are clashes"}, {"grants": ["fullSquares"], "words": "There are clashes"}]),
     [{"grants": ["noDefinition"], "words": "There are clashes"}])

# Listener 4189: letters struck out of every clue before it is solved, one or a group.
STRUCK = "Each clue contains either a single letter or a group of consecutive letters that must be removed before solving"
spare = {"grants": ["spareLetters"], "words": STRUCK}
struck = {"id": "listener-99999", "preamble": f"{STRUCK}, always leaving real words.", "entries": ENTRIES}
same("struck letters are granted for every clue", preamble_grants.with_squares_read(struck, []), [spare])
same("once", preamble_grants.with_squares_read(struck, [spare]), [spare])
same("and soundly", preamble_grants.problems({**struck, "preambleGrants": [spare]}), [])
same("a word to remove is another device", preamble_grants.with_squares_read({"preamble": "Each clue contains a word that must be removed before solving."}, []), [])
sys.exit(1 if fails else 0)
