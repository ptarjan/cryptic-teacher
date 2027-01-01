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


PAVED = ("All clues are normal. Lights commence from the number indicated and run horizontally or vertically as indicated. However, when a bar is reached the light "
         "may then be displaced by a line (horizontal lights) or column (vertical lights) until a further bar is reached and so on until the end of the light. "
         "All lights are displaced at least once.")
STEPPED = ("ABGH", "EFCD", "AF", "BE", "CH", "DG")


def lined(labels, heads):
    """The clue lines so labelled, under the headings `heads` {where a list starts: its heading}."""
    return [{**({"heading": heads[k]} if k in heads else {}), "label": name, "clue": {"text": "Word"}} for k, name in enumerate(labels)]


def displaced(rows=("ABCD", "EFGH"), lights=STEPPED, **change):
    """Two rows with a bar down the middle and one between them: two across lights that change rows at it, and four down that change columns."""
    return ({"preamble": PAVED, "openGrid": OWN, "dimensions": {"cols": 4, "rows": 2}, "bars": ["b+bb", ".r.."],
             "marked": [{"x": k, "y": 0, "text": str(k + 1)} for k in range(4)] + [{"x": 0, "y": 1, "text": "5"}],
             "offGrid": lined("151234", {0: "Across", 2: "Down"}), **change},
            letters(rows), {f"{k}-offgrid": w for k, w in enumerate(lights, 1)})


def test_displaced():
    check("the page displaces its lights", P.stated(displaced()[0]) and P.displaced(displaced()[0]))
    check("each light changes lines at a bar", P.lay(*displaced()) == ({
        "1-offgrid": "0,0 1,0 2,1 3,1", "2-offgrid": "0,1 1,1 2,0 3,0", "3-offgrid": "0,0 1,1", "4-offgrid": "1,0 0,1",
        "5-offgrid": "2,0 3,1", "6-offgrid": "3,0 2,1"}, None))


def test_displaced_refused():
    def why(first=None, **kw):
        return P.lay(*displaced(**({"lights": (first, *STEPPED[1:])} if first else {}), **kw))[1] or ""
    check("an altered answer", "1-offgrid: ABGX does not read from 1" in why("ABGX"))
    check("one never displaced", "1-offgrid: ABCD does not read from 1" in why("ABCD"))
    check("one that stops inside a run", "1-offgrid: ABG does not read from 1" in why("ABG"))
    check("one that changes lines at no bar", "1-offgrid: AFGH does not read from 1" in why("AFGH"))
    check("one that reads two ways", "4-offgrid: BE reads from 2 in more ways" in why(rows=("ABCD", "EFEH"), lights=("ABEH", "EFCD", "AF", "BE", "CH", "DE")))
    check("two lights in one square", "in two down lights" in why(lights=("ABGH", "EFCD", "AF", "BE", "CF", "DG")))
    check("a run in no light", "in no across light" in why(lights=("ABGH", *STEPPED[2:]), offGrid=lined("11234", {0: "Across", 1: "Down"})))
    check("a number inside a run", "no one number that starts a run" in why(marked=[{"x": 1, "y": 0, "text": "1"}]))
    check("with no bars it is no such page", not P.stated({k: v for k, v in displaced()[0].items() if k != "bars"}))
    check("nor where some are not displaced", not P.stated(displaced(preamble=PAVED.replace("All lights are", "Some lights are"))[0]))


DEALT = ("one group read continuously from the left hand to the right hand margin, the other group starting from an unspecified square in the line again read "
         "continuously circling round to the starting point. Down clues are normal, but the lights also circle, and with the exception of 1 rev. and 2 are jumbled.")
ROUND = ("CATATC", "OWEEOW", "NIPIPN", "SLYLYS", "CSNO", "AW", "TYPE", "LI")


def circled(change=None, rows=("CAT", "OWE", "NIP", "SLY"), **kw):
    """Four rows of two answers each, over four down lights: 1 and 3 go on over the foot to a bar, 2 stops at 4, and 4 at the foot above 2."""
    return ({"preamble": DEALT, "openGrid": OWN, "dimensions": {"cols": 3, "rows": 4}, "bars": ["b.b", "...", "...", "..."],
             "edgeLabels": {"left": {"labels": list("ABCD")}}, "marked": [
                 {"x": x, "y": y, "text": name} for name, x, y in (("1", 0, 1), ("2", 1, 0), ("3", 2, 1), ("4", 1, 2))],
             "offGrid": lined("ABCD1234", {0: "Across", 4: "Down"}), **kw},
            letters(rows), {**{f"{k}-offgrid": w for k, w in enumerate(ROUND, 1)}, **(change or {})})


def test_circled():
    check("the page circles its lights", P.stated(circled()[0]) and P.circled(circled()[0]) == {"1": True, "2": False})
    paths, why = P.lay(*circled())
    check("a row is read twice, and a down light goes on over the foot", why is None and paths["1-offgrid"] == "0,0 1,0 2,0 1,0 2,0 0,0"
          and [paths[f"{k}-offgrid"] for k in (5, 6, 7, 8)] == ["0,1 0,2 0,3 0,0", "1,0 1,1", "2,1 2,2 2,3 2,0", "1,2 1,3"])
    check("how an answer came to be its run", (P.steps("CSNO", "ONSC"), P.steps("TYPE", "PETY")) == ([{"op": "reversal"}], [{"op": "anagram"}]))


def test_circled_refused():
    def why(change=None, **kw):
        return P.lay(*circled(change, **kw))[1] or ""
    check("an altered first answer", "1-offgrid: COT does not read from margin" in why({"1-offgrid": "COTATC"}))
    check("an altered second answer", "1-offgrid: TAC does not read round" in why({"1-offgrid": "CATTAC"}))
    check("a second answer that is the first", "1-offgrid: CAT does not read round" in why({"1-offgrid": "CATCAT"}))
    check("one answer alone", "1-offgrid" in why({"1-offgrid": "CAT"}))
    check("an altered jumble", "7-offgrid: EPYT is no jumble of TAPE" in why({"7-offgrid": "TAPE"}))
    check("a light the preamble has jumbled, and is not", "8-offgrid: IL is no jumble of IL" in why({"8-offgrid": "IL"}))
    check("one it has as it is, and is jumbled", "has 2 as it is" in why({"6-offgrid": "WA"}))
    check("one it has reversed, and is not", "has 1 reversed" in why({"5-offgrid": "ONSC"}))
    check("a square in no down light", "each square once" in why({"7-offgrid": "PE"}, bars=["b.b", "...", "..b", "..."]))
    check("a number with no clue", "one for each number" in why(offGrid=lined("ABCD123", {0: "Across", 4: "Down"})))
    check("a row with no clue", "one for each letter" in why(offGrid=lined("ABC1234", {0: "Across", 3: "Down"})))
    check("with another sentence it is no such page", not P.stated(circled(preamble=DEALT.replace("circling round", "going on"))[0]))


def filed(page):
    """(the page with its lines solved as the filer writes them, its letters)."""
    puzzle, held, told = page
    for cid, path in P.lay(puzzle, held, told)[0].items():
        item = puzzle["offGrid"][int(cid.split("-")[0]) - 1]
        item.update(path=path, solution="".join(held[tuple(map(int, sq.split(",")))] for sq in path.split()))
        if item["solution"] != told[cid]:
            item["alteration"] = {"from": told[cid], "steps": P.steps(told[cid], item["solution"])}
    return puzzle, held


def test_laid_bits():
    check("a displaced light may stop at a bar or go on into a run there", [round(2 ** n) for n in P.laid_bits(*filed(displaced()))[0].values()] == [3, 3, 3, 4, 4, 3])
    check("a circled row has one square to choose, a jumble its order, and what is not jumbled nothing",
          [round(2 ** n) for n in P.laid_bits(*filed(circled()))[0].values()] == [3] * 4 + [1, 1, 24, 2])
    check("no other page is priced so", P.laid_bits({"preamble": "All clues are normal.", "openGrid": OWN}, {}) is None)
    for page in (displaced, circled):
        puzzle, held = filed(page())
        puzzle["offGrid"][0]["path"] = " ".join(puzzle["offGrid"][0]["path"].split()[::-1])
        check("a path the rule does not give", "the preamble's rule lays it" in P.laid_bits(puzzle, held)[1])
        puzzle, held = filed(page())
        check("a letter changed in the grid", bool(P.laid_bits(puzzle, {**held, (0, 0): "X"})[1]))
    puzzle, held = filed(circled())
    puzzle["offGrid"][6]["alteration"]["from"] = "TAPE"
    check("an altered answer of a jumbled light", "is no jumble of TAPE" in P.laid_bits(puzzle, held)[1])


for test in (test_chain, test_chain_refused, test_turned, test_turned_refused, test_displaced, test_displaced_refused, test_circled, test_circled_refused, test_laid_bits):
    test()
sys.exit(1 if fails else 0)
