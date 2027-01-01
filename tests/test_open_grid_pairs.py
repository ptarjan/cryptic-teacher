#!/usr/bin/env python3
# Listener 4317's two forms: two clues at one number whose answers make one entry (openGrid.pairs, `entered`), and down
# answers that go in somewhere else than at their numbers (openGrid.moved, `path`).
#
#     python3 tests/test_open_grid_pairs.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import _path  # puts tools/ on sys.path
import apply_solution
import file_typed_pages as typed
import open_grid
import place_lines
import solve_packet
from _check import indented as check, fails

WORDS = ("Two down answers must be relocated. Two pairs of answers must have certain letters removed to form the word for entry. "
         "The grid is not symmetrical.")
NUMBERS = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (0, 3): 4, (0, 4): 5, (2, 0): 6}
LIST = [("Across", "1", "Greeting", "4"), (None, None, "Threatening", "7"), (None, "6", "Writer of fables", "5"), (None, None, "Light", "4"),
        ("Down", "1", "That man's", "3"), (None, "2", "No", "3"), (None, "3", "Spoil", "3"), (None, "4", "Yes", "3"), (None, "5", "Water", "3")]
ANSWERS = ["HIYA", "OMINOUS", "AESOP", "AIRY", "HIS", "NAY", "MAR", "YEP", "SEA"]
ROWS = ["HYMNS", "IEAAE", "SPRYA"]


def typed_page(way="heading pairs moved", lines=LIST, words=WORDS):
    loose = [{**({"heading": heading} if heading else {}), **({"label": label} if label else {}), "clue": {"text": text, "enumeration": count}}
             for heading, label, text, count in lines]
    return typed.open_puzzle(["....."] * 3, NUMBERS, {}, words, ("The grid is not symmetrical.", way), [loose, copy.deepcopy(loose)])


def page(words=WORDS, **kw):
    body, why = typed_page(**kw)
    assert why is None, why
    return {"dimensions": {"cols": 5, "rows": 3}, "preamble": words, **copy.deepcopy(body)}


def solved():
    p = page()
    for entry, row in zip(p["entries"], ROWS, strict=True):
        entry["solution"] = row
    for item, word in zip(p["offGrid"], ANSWERS, strict=True):
        item["solution"] = word
    p["offGrid"][0]["entered"], p["offGrid"][2]["entered"] = "HYMNS", "SPRY"
    p["offGrid"][5]["path"], p["offGrid"][7]["path"] = "3,0 3,1 3,2", "1,0 1,1 1,2"
    return p


def said(puzzle, words):
    return any(words in why for why in open_grid.faults(puzzle))


def changed(line, **keys):
    """The solved page with `keys` set on one line of its list, or taken off it where None."""
    p = solved()
    for key, value in keys.items():
        if value is None:
            del p["offGrid"][line][key]
        else:
            p["offGrid"][line][key] = value
    return p


p = page()
check("the second clue of a number takes its label", [i["label"] for i in p["offGrid"]] == ["1", "1", "6", "6", "1", "2", "3", "4", "5"])
check("the unsolved page stands", open_grid.faults(p) == [])
check("its pairs are found", [(name, at) for name, at, _ in open_grid.paired(p)] == [("1", "across"), ("6", "across")])
check("a second clue needs `pairs`", "not one printed number with a clue" in (typed_page("heading")[1] or ""))
check("the preamble counts the pairs", any("head two lines" in why for why in open_grid.faults(page(lines=LIST[:3] + LIST[4:]))))
check("three clues at a number are no pair", any("head two lines" in why for why in open_grid.faults(page(lines=LIST[:2] + LIST[1:]))))
p["preamble"] = "The grid is not symmetrical."
check("the preamble says both", said(p, "`pairs` is of") and said(p, "`moved` is of"))

check("the solved page stands", open_grid.faults(solved()) == [])
check("a pair states its word", said(changed(0, entered=None), "a solved pair has"))
check("a word needs both answers", said(changed(1, solution=None), "a solved pair has"))
check("the word is the two answers in order", said(changed(2, entered="SPYR"), "less every one"))
check("one of the letters left is a fault", said(changed(2, entered="ASPRY"), "less every one"))
check("the letters that go are the same ones each time", said(changed(0, entered="HIYMINS"), "goes from the pair"))
check("`entered` is the first line's", said(changed(1, entered="HYMNS"), "on the first line"))
check("a line that is no pair has none", said(changed(4, entered="HIS"), "on the first line"))

check("as many lines are moved as the preamble counts", said(changed(5, path=None), "counts 2 down answers"))
check("and no more", said(changed(8, path="4,0 4,1 4,2"), "counts 2 down answers"))
check("a moved answer is not at its number", said(changed(5, path="1,0 1,1 1,2"), "starts at its number"))
check("it goes straight down", said(changed(5, path="3,0 4,0 3,2"), "down a column"))
check("its squares read it", said(changed(5, path="2,0 2,1 2,2"), "read along its path"))
check("an across line is not moved", said(changed(0, path="0,0 1,0 2,0 3,0 4,0"), "path"))
check("a moved line has an answer", said(changed(5, solution=None), "no answer has a `path`"))
p = solved()
del p["openGrid"]["moved"]
check("a path needs `moved`", said(p, "path"))

told = solve_packet.open_way(page())
check("the packet says what to give for both", "1 across, 6 across" in told and '"1-offgrid"' in told and "2 of the down answers" in told)
held = [item for _, item in place_lines.Page(page()).lines]
check("no count places a pair or a down answer", held == [])

fill = {f"{k}-offgrid": {"answer": word} for k, word in enumerate(ANSWERS, 1)}
fill["1-offgrid"]["entered"], fill["3-offgrid"]["entered"] = "hymns", "SPRY"
fill["6-offgrid"]["path"], fill["8-offgrid"]["path"] = "3,0 3,1 3,2", "1,0 1,1 1,2"
p = page()
ids = [apply_solution.entry_id(e) for e in p["entries"]]
_, why = apply_solution.loose_fill(p, {**fill, **dict(zip(ids, ROWS, strict=True))})
check("a fill files both", not why and p["offGrid"][0].get("entered") == "HYMNS" and p["offGrid"][5].get("path") == "3,0 3,1 3,2")
p = page()
_, why = apply_solution.loose_fill(p, {**copy.deepcopy(fill), **dict(zip(ids, ROWS, strict=True)), "1-offgrid": {"answer": "HIYA"}})
check("and one without the word is refused", any("a solved pair has" in str(one) for one in why))


raise SystemExit(bool(fails))
