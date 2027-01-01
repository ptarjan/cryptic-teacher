#!/usr/bin/env python3
# Each clue's squares from what the preamble says of them, and the printed solution held to it (tools/page_rules.py).
#
#     python3 tests/test_page_rules.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import page_rules as P
from _check import indented as check, fails

OWN = {"ownNames": True}


def letters(rows):
    return {(x, y): ch for y, row in enumerate(rows) for x, ch in enumerate(row)}


def chain(words=("ABCD", "CDEF", "EFAB"), count="three", lines="1", down=("1 & 2R", "2R", "3")):
    """A closed chain of six letters in two rows, CDEF entered backwards from a label with R, over three columns of one run each."""
    return ({"preamble": f"The across lights form a continuous chain of {count} words, each of which begins with the last two letters of its predecessor. "
                         f"But only in lines {lines} does a word actually begin at the beginning of a line.",
             "openGrid": OWN, "dimensions": {"cols": 3, "rows": 2}, "bars": ["...", "..."], "marked": [{"x": k, "y": 0, "text": str(k + 1)} for k in range(3)],
             "offGrid": [{"label": f"{k}{'R' if w == 'CDEF' else ''}", "clue": {"text": "Word"}} for k, w in enumerate(words, 1)]
             + [{"label": name, "clue": {"text": "See 1." if name == "2R" else "Run"}, **({} if k else {"heading": "Down"})} for k, name in enumerate(down)]},
            letters(("ABC", "DEF")),
            {**{f"{k}-offgrid": w[::-1] if w == "CDEF" else w for k, w in enumerate(words, 1)}, "4-offgrid": "ADEB", "6-offgrid": "CF"})


def laid(page, grid, told):
    return P.lay(page, grid, {**P.leaders(page, told), **told})


def test_chain():
    page, grid, told = chain()
    check("the page is a chain", P.stated(page) and P.chained(page) == 3)
    check("a line that says See 1 has that line's answer", P.leaders(page, told) == {"5-offgrid": "ADEB"})
    check("each word runs on over the ends of the rows, and one with R from its far end", laid(page, grid, told) == ({
        "1-offgrid": "0,0 1,0 2,0 0,1", "2-offgrid": "2,1 1,1 0,1 2,0", "3-offgrid": "1,1 2,1 0,0 1,0",
        "4-offgrid": "0,0 0,1 1,1 1,0", "5-offgrid": "0,0 0,1 1,1 1,0", "6-offgrid": "2,0 2,1"}, None))


def test_chain_refused():
    def why(change=None, **kw):
        page, grid, told = chain(**kw)
        return laid(page, grid, {**told, **(change or {})})[1] or ""
    check("another number of words", "chain of 4" in why(count="four"))
    check("clues out of the chain's order", "order of the chain" in why(words=("CDEF", "ABCD", "EFAB")))
    check("a word the print does not hold", "3-offgrid: EFAX does not read along the rows" in why({"3-offgrid": "EFAX"}))
    check("words that do not come once round", "once round" in why({"3-offgrid": "EFA"}))
    check("a word at the start of a line the preamble does not name", "lines [1]" in why(lines="1 and 2"))
    check("a down answer the print does not hold", "4-offgrid: ADBE does not read" in why({"4-offgrid": "ADBE"}))
    check("a run no down clue takes", "take each run" in why(down=("1", "2R", "3")))
    check("a label that is no run", "names no run" in why(down=("1 & 2R", "2R", "4")))
    check("with no bars it is no such page", not P.stated({k: v for k, v in chain()[0].items() if k != "bars"}))
    check("nor with another sentence", not P.stated({**chain()[0], "preamble": "The lights form a chain."}))


RULE = ("the required transformation depends upon the initial letter of the light, as follows: Initial letter A – D: quarter turn anti-clockwise E – I: quarter "
        "turn clockwise J – O: half turn P – S: reflection in the horizontal axis T – Z: reflection in the vertical axis Thus if the answer to A1 were BAD, it "
        "would be entered upwards from 1C: if EEL, downwards from 3A: if LAP, backwards from C3: if RAT, forwards from C1: and if WAX backwards from A3. ")
LINES = [("A1", "GOM"), ("B1", "OSX"), ("C1", "EXC"), ("1A", "GTE"), ("1A", "CUM"), ("2A", "TSU")]


def turned(lines=LINES, said="There are no unchecked letters.", rule=RULE):
    return ({"preamble": rule + said, "openGrid": OWN, "dimensions": {"cols": 3, "rows": 3},
             "edgeLabels": {"top": {"labels": ["1", "2", "3"]}, "left": {"labels": ["A", "B", "C"]}},
             "offGrid": [{"label": name, "clue": {"text": "Word"}} for name, _ in lines]},
            letters(("ETG", "XSO", "CUM")), {f"{k}-offgrid": word for k, (_, word) in enumerate(lines, 1)})


def test_turned():
    page, grid, told = turned()
    check("the page turns its lights", P.stated(page) and P.turned(page)["G"] == "quarter turn clockwise")
    check("each light is turned by its first letter", laid(page, grid, told) == ({
        "1-offgrid": "2,0 2,1 2,2", "2-offgrid": "2,1 1,1 0,1", "3-offgrid": "0,0 0,1 0,2",
        "4-offgrid": "2,0 1,0 0,0", "5-offgrid": "0,2 1,2 2,2", "6-offgrid": "1,0 1,1 1,2"}, None))


def test_turned_refused():
    def why(**kw):
        return laid(*turned(**kw))[1] or ""
    check("an answer the print does not hold", "2-offgrid: OSY does not read" in why(lines=[*LINES[:1], ("B1", "OSY"), *LINES[2:]]))
    check("one that leaves the diagram", "does not go in the diagram" in why(lines=[("A2", "GOM"), *LINES[1:]]))
    check("two lines in one light", "same light" in why(lines=[*LINES, LINES[0]]))
    check("squares in one light where the preamble has none", "3 squares" in why(lines=LINES[:5]))
    check("as many as it says", why(lines=LINES[:5], said="only three letters are unchecked") == "")
    check("a square in no light", "fewer than two" in why(lines=LINES[:3], said="only nine letters are unchecked"))
    check("an example the rule does not give", "enters BAD" in why(rule=RULE.replace("from 1C", "from 2C")))
    check("a way with no example", "example of each way" in why(rule=RULE.replace("if RAT, forwards from C1: ", "")))
    check("a rule that leaves letters out is no such page", not P.stated(turned(rule=RULE.replace("T – Z", "U – Z"))[0]))


for test in (test_chain, test_chain_refused, test_turned, test_turned_refused):
    test()
sys.exit(1 if fails else 0)
