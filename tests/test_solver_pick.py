#!/usr/bin/env python3
# The "Solvers' pick" mark (tools/solver_pick.py): a clue two or more commenters named as a favourite
# or clue of the day. The finders read the answer or grid reference beside a cue; a clue is a pick at
# two different commenters; the table holds clue ids and no names; the build puts `pick: true` on
# the browser's annotation, never in a puzzle file, and never on a clue the walkthrough does not show.
#
#     python3 tests/test_solver_pick.py
import _path  # puts tools/ on sys.path
import json
import re
import sys

import enjoyment_gather as G
import fetch_puzzle
import solver_pick as S

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print("ok  ", what)
    else:
        fails += 1
        print(f"FAIL {what}: want {want!r}, got {got!r}")


ANSWERS = [("1-across", "PLOUGHSHARE"), ("15-across", "TRANSLATE"), ("22-down", "DROOL"), ("9-down", "WAPITI"),
           ("13-across", "GENTILITY"), ("4-down", "VICTORIA"), ("24-across", "ALPHABET"), ("2-down", "ZEBRA"),
           ("18-across", "CHARLIE"), ("15-down", "DELTAS")]
NAMES = S.Names(ANSWERS)

# --- Times for the Times: a cue, and the answer or grid reference beside it
for text, want in (
        ("CoD to PLOUGHSHARE, the pick of several clues written for amusement.", {"1-across"}),
        ("COD to the witty ‘translate’.", {"15-across"}),
        ("My favourite was DROOL.", {"22-down"}),
        ("5d, 20ac, 25ac, although I think my COD would be 9d.", {"9-down"}),
        ("I enjoyed this. COD 9", {"9-down"}),
        ("My least favourite was DROOL.", set()),
        ("LOI was DROOL, not a favourite.", set()),
        ("Favourite setter is Paul, WAPITI was fine.", set()),
        ("DROOL was a lovely word", set())):
    check(f"Times: {text}", want, S.find(text, NAMES, "timesforthetimes"))

# --- fifteensquared: lists of liked clues
for text, want in (
        ("My favourites were 9d, 24a, 18a, 15d, 13a, 2d.", {"9-down", "24-across", "18-across", "15-down", "13-across", "2-down"}),
        ("I particularly liked GENTILITY and 4d.", {"13-across", "4-down"}),
        ("ALPHABET was my favourite.", {"24-across"}),
        ("Not a fan of DROOL, never liked it.", set()),
        ("I liked DROOL but could not parse it.", {"22-down"}),   # the finder's known looseness, held as measured
        ("A pleasant puzzle overall.", set())):
    check(f"fifteensquared: {text}", want, S.find(text, NAMES, "fifteensquared"))
check("a comment with no cue is not even read", False, S.cued("ALPHABET and ZEBRA were in it", "timesforthetimes"))

# --- two commenters make a pick; one commenter twice does not; the table has no names
tally = S.Tally("timesforthetimes")
tally.add("times-1", "Alice Example", "COD: PLOUGHSHARE")
tally.add("times-1", "Alice Example", "Still my favourite, PLOUGHSHARE")
tally.add("times-1", "Bob Example", "COD to DROOL")
tally.add("times-1", "Cara Example", "I agree, DROOL was the COD")
tally.add("times-2", "Alice Example", "COD 9")
tally.add("times-2", "Dee Example", "nothing to pick out here")
table = tally.table(lambda pid: ANSWERS)
check("a clue two commenters named is picked, one named twice by one is not",
      {"times": {"1": ["22-down"]}}, table)
check("no commenter's name reaches the table", False, "Example" in json.dumps(table))
order = S.Tally("timesforthetimes")
for who in ("Bob", "Cara"):
    for answer in ("DROOL", "ZEBRA", "WAPITI"):
        order.add("times-3", who, f"COD to {answer}")
check("the table lists clues in grid order", {"times": {"3": ["2-down", "9-down", "22-down"]}}, order.table(lambda pid: ANSWERS))

# --- looking a puzzle's picks up
data = {"timesforthetimes": {"times": {"1": ["22-down"]}}, "fifteensquared": {"times": {"1": ["9-down"]}, "cryptic": {"5": ["1-across"]}}}
check("picks of a puzzle, from every source", {"22-down", "9-down"}, S.picks("times-1", data))
check("a puzzle nobody picked in has none", set(), S.picks("times-7", data))

# --- the browser's annotation
ann = {"answer": "DROOL", "wordplay": None, "linkWords": [], "features": {}}
check("a picked clue's annotation carries the mark", True, fetch_puzzle.browser_annotation(ann, True).get("pick"))
check("an unpicked one carries none", False, "pick" in fetch_puzzle.browser_annotation(ann))
check("the mark is a separate fact from Nice clue", False, "nice" in fetch_puzzle.browser_annotation(ann, True))
check("a see-clue, which shows no walkthrough, carries none", False, "pick" in fetch_puzzle.browser_annotation({**ann, "seeClue": "1-across"}, True))
check("a withheld clue carries none", False, "pick" in fetch_puzzle.browser_annotation({**ann, "withheld": "unsound"}, True))
check("a clue with both marks carries both", {"nice": True, "pick": True}, {
    k: v for k, v in fetch_puzzle.browser_annotation(
        {**ann, "features": {"joke": "pun", "aptDefinition": True}}, True).items() if k in ("nice", "pick")})

# --- the committed file
picks = S.load()
check("the committed file is written as dump() writes it", G.dump(picks), S.DATA.read_text(encoding="utf-8"))
ids = [e for t in picks.values() for s in t.values() for v in s.values() for e in v]
check("it holds only clue ids", True, bool(ids) and all(re.fullmatch(r"\d+-(?:across|down)", e) for e in ids))
check("and covers both blogs and Cracking the Cryptic", {*S.BLOGS, S.CTC}, set(picks))
check("the file stays small enough to ship", True, S.DATA.stat().st_size < 512 * 1024)

sys.exit(1 if fails else 0)
