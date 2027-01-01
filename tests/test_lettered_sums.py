#!/usr/bin/env python3
# Numbers in no light given by a sum on the lettered lights (tools/lettered_sums.py), and the mark of an answer the
# printed solution does not show (solutions.workedOut, tools/provenance.py).
#
#     python3 tests/test_lettered_sums.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as archive
import hand_answers as H
import lettered_sums as L
import provenance
import source_rows
from _check import indented as check, fails

RULE = "Each letter in the clues stands for a number formed from a set of consecutive digits, zero excluded."


def light(number, label, y, clue, solution=None):
    return {"number": number, "label": label, "direction": "across", "position": {"x": 0, "y": y}, "length": 2,
            "clue": {"text": clue}, "solution": solution}


def puzzle(z="Z = a + 2b", b="b = a + 11"):
    """a = 12, b = 23; Z goes in no light."""
    return {"id": "listener-1", "number": 1, "numeric": True, "preamble": RULE, "date": "2000-01-01",
            "source": {"publisher": "Times", "retrievedFrom": "newspaper", "acquiredBy": archive.TOOL, "acquiredOn": "2026-01-01",
                       "gridOrigin": "published", "url": "https://archive.org/details/listener-1"},
            "dimensions": {"cols": 2, "rows": 2},
            "solutions": {"origin": "unsolved"}, "entries": [light(1, "a", 0, "a = 12"), light(2, "b", 1, b)],
            "offGrid": [{"label": "Z", "notEntered": True, "clue": {"text": z}}]}


def grid(*rows):
    return {(x, y): ch for y, row in enumerate(rows) for x, ch in enumerate(row)}


def refused(text, **values):
    try:
        L.work(text, values)
    except L.NoSum:
        return True
    return False


def test_work():
    check("letters side by side multiply before a / divides", L.work("8h³/27d³", {"h": 3, "d": 2}) == 1)
    check("a fraction sign, a square and a bracket", L.work("¼a²(b − 1)", {"a": 4, "b": 3}) == 8)
    check("an unknown letter is no sum", refused("a + q", a=1))
    check("nor is an open bracket", refused("(a + 1", a=1))
    check("nor a division by nothing", refused("a/b", a=1, b=0))


def test_answers():
    check("the sum on the printed lights gives the number", L.answers(puzzle("Z = 2b - a"), grid("12", "23")) == ({"1-offgrid": "34"}, None))
    check("one that breaks the preamble's rule of digits is refused", "consecutive" in L.answers(puzzle("Z = a + b"), grid("12", "24"))[1])
    check("so is one that is no multiple of what its clue says", "multiple" in L.answers(
        puzzle("Z (a multiple of a) = 2b - a"), grid("12", "23"))[1])
    check("and a light whose own clue the grid breaks", "is not true" in L.answers(puzzle("Z = 2b - a", "b = a + 12"), grid("12", "23"))[1])
    check("a square not read works out none", "no number" in L.answers(puzzle("Z = 2b - a"), grid("12", "2?"))[1])
    plain = {**puzzle(), "preamble": "Solve."}
    check("a puzzle whose letters are not numbers has no such line", L.lines(plain) == {} and L.answers(plain, {}) == ({}, None))


def test_faults():
    filed = puzzle("Z = 2b - a")
    filed["entries"][0]["solution"], filed["entries"][1]["solution"] = "12", "23"
    filed["offGrid"][0]["solution"] = "34"
    check("a filed page that adds up has none", L.faults(filed) == [])
    filed["offGrid"][0]["solution"] = "43"
    check("one that does not has", len(L.faults(filed)) == 1)


def test_in_figures():
    page = {**puzzle(), "numeric": None}
    read = lambda *grids: {str(i): [{"number": "1", "grid": g}] for i, g in enumerate(grids)}
    check("figures from every reader show a numerical", H.in_figures(page, read(["12", "23"], ["12", "2?"])))
    check("one letter does not", not H.in_figures(page, read(["12", "23"], ["12", "2A"])))
    check("nor does one reader", not H.in_figures(page, read(["12", "23"])))
    check("a page marked so already needs nothing", not H.in_figures(puzzle(), read(["12", "23"], ["12", "23"])))


def test_put_right():
    page = {"id": "listener-1", "entries": [light(1, "1", 0, "x"), {**light(1, "1", 0, "y"), "direction": "down"}]}
    held, rows = grid("AB", "C#"), source_rows.SOURCE_ANSWER_WRONG
    page["entries"][1]["position"] = {"x": 0, "y": 0}
    down, across = ("listener-1", "1-down"), ("listener-1", "1-across")
    check("no row, no change", H.put_right(page, held) == (held, None))
    try:
        rows[across] = ("AB", "EB", "why")
        check("a crossed square needs a row at both its lights", "not alike" in H.put_right(page, held)[1])
        rows[down] = ("AC", "EC", "why")
        check("with both it is put right", H.put_right(page, held) == ({**held, (0, 0): "E"}, None))
        check("a print that is not the word the row quotes is left", H.put_right(page, {**held, (0, 0): "D"})[0][0, 0] == "D")
        rows.pop(down)
        two = {"id": "listener-1", "entries": [{**light(1, "1", 0, "x"), "length": 3}]}
        typed = {(0, 0): "AC", (1, 0): "", (2, 0): "CB"}
        rows[across] = ("AC//CB", "AO//CB", "why")
        check("two letters a square are put right a square at a time", H.put_right(two, typed) == ({**typed, (0, 0): "AO"}, None))
        check("and only where every square is as the row quotes it", H.put_right(two, {**typed, (2, 0): "CD"})[0][0, 0] == "AC")
    finally:
        rows.pop(across, None)
        rows.pop(down, None)


def test_worked_out():
    filed = puzzle()
    filed["solutions"] = {"origin": "published", "workedOut": {"1-offgrid": "sum"}}
    said = lambda p: any("workedOut" in f for f in provenance.check(p))
    check("a line with no answer cannot be marked", said(filed))
    filed["offGrid"][0]["solution"] = "34"
    check("an answer the grid does not show can", provenance.unprinted_lines(filed) == ["1-offgrid"] and not said(filed))
    check("and must be", said({**filed, "solutions": {"origin": "published"}}))
    check("a model's own answer needs no mark", not said({**filed, "solutions": {"origin": "model", "model": "opus"}}))
    for form in ("openGrid", "columnWords"):
        # an entered line: the fixture's Z goes in no light, which is the one kind a grid does not show
        line_in = {k: v for k, v in filed["offGrid"][0].items() if k != "notEntered"}
        page = {**copy.deepcopy(filed), form: True, "offGrid": [line_in]}
        shown = lambda **line: provenance.unprinted_lines({**page, "offGrid": [{**page["offGrid"][0], **line}]}) == []
        turned = {"from": "43", "steps": [{"op": "reversal"}]}
        check(f"the grid of an {form} page shows its lines", shown())
        check("and a word turned round in it", shown(alteration=turned))
        check("not a line kept out of the grid", not shown(notEntered=True))
        check("nor a word altered", not shown(alteration={"from": "35", "steps": [{"op": "substitution"}]}))
        check("nor one whose clue builds the letters entered", not shown(alteration={**turned, "builds": "entered"}))
    for key in ("visits", "placed"):
        check(f"the numbers in solutions.{key} show it", provenance.unprinted_lines(
            {**filed, "solutions": {"origin": "published", key: {}}}) == [])
    check("not where a person read it in print", said({**filed, "solutions": {**filed["solutions"], "hand": {"1-offgrid": "2026-11-06"}}}))
    check("nor on a model's own solve", said({**filed, "solutions": {**filed["solutions"], "origin": "model"}}))
    lit = copy.deepcopy(filed)
    lit["offGrid"][0]["path"] = [{"x": 0, "y": 0}, {"x": 1, "y": 0}]
    check("a line whose squares spell it is shown", provenance.unprinted_lines(lit) == [])


for case in (test_work, test_answers, test_faults, test_in_figures, test_put_right, test_worked_out):
    case()
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
