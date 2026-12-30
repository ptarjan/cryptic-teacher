#!/usr/bin/env python3
# Squares of several letters told only by the page's counts (Listener 1678): the counts are of whole words, over some lights'
# squares and short of none. Two readers name those lights, the page's counts and grid bear them out, and a fill proves the
# squares by there being no other way to cut the answers with as few (preamble_grants.BY_COUNTS, full_squares).
#
#     python3 tests/test_counted_squares.py
import _path  # puts tools/ on sys.path
import copy
import sys

import cloud_burn
import file_typed_pages as typed
import full_squares
import preamble_grants as G
import puzzle_integrity
import puzzle_schema
import reconstruct_grid
import solve_packet
import story_clues
from _check import got_want_below as same, fails

ROWS = [".....", ".#.#.", ".....", ".#.#.", "....."]
AT = {(0, 0): 1, (0, 2): 2, (0, 4): 3, (2, 0): 4, (4, 0): 5}
STORY = "Six 1A (6) met a 1D (6) by the 2 (5), and 3D (5) ran. Then 4A (5) sang of 5 (5)."
OVER = ["1-across", "1-down"]
SEEN = {"why": "counts", "lights": OVER}


def page(text=STORY, **more):
    entries = [{"number": n, "direction": d, "position": {"x": c[0][1], "y": c[0][0]}, "length": len(c), "clue": {"lines": []}}
               for (n, d), c in reconstruct_grid.light_cells(ROWS).items()]
    return {"id": "listener-1", "preamble": "A story.", "runningClues": True, "looseClues": True, "dimensions": {"cols": 5, "rows": 5},
            "entries": sorted(entries, key=lambda e: (e["direction"], e["number"])),
            "offGrid": [{"clue": {"text": text}, "noAnswer": True}], **more}


def read(text=STORY, over=OVER):
    return story_clues.read([text, text], [ROWS, ROWS], [AT, AT], over)[1]


same("a story whose counts are over the lights two readers name is read", read(), None)
same("not one nobody says it of", "cites do not fit" in read(over=()), True)
same("nor one short of its light", "cites do not fit" in read(STORY.replace("1A (6)", "1A (4)")), True)

filed = page()
same("the lights are filed with their counts", (typed.lay_counted(filed, SEEN), filed["preambleGrants"], filed["fullSquares"]), (None, [
    {"grants": ["fullSquares"], "why": "counts", "lights": {"1-across": 6, "1-down": 6}, "preambleUnread": True}], []))
same("the schema takes it, and the check", ([w for w in puzzle_schema.validate(puzzle_schema.order(filed)) if "preambleGrants" in w],
                                            G.problems(filed)), ([], []))
same("the text's cites are no strays by it", typed.typed_forms.stray_refs(filed), [])
same("a page with no such row is untouched", (typed.lay_counted(bare := page(), None), "preambleGrants" in bare), (None, False))
for name, text, lights, says in (
        ("one light alone may be a misprint", STORY.replace("1D (6)", "1D (5)"), ["1-across"], "may be a misprint"),
        ("a count short of its light", STORY.replace("2 (5)", "2 (4)"), OVER, "not all of whole words"),
        ("a light the counts do not say", STORY, ["1-across", "2-down"], "the page's counts say"),
        ("a light left out", STORY.replace("3D (5)", "3D (7)"), OVER, "the page's counts say"),
        ("a light counted twice over", STORY + " And 4A (6).", OVER, "counts 4-across as [5, 6]")):
    same(f"held: {name}", says in (typed.lay_counted(page(text), {**SEEN, "lights": lights}) or ""), True)

listed = {"id": "listener-1", "dimensions": {"cols": 5, "rows": 5}, "entries": [
    {**e, "clue": {"text": "A clue", "enumeration": "6" if f"{e['number']}-{e['direction']}" in OVER else "5"}} for e in page()["entries"]]}
same("a page of plain clues, with no preamble", (typed.lay_shapes(listed, {"fullSquares": SEEN}), G.problems(listed), G.unread(listed)),
     (None, [], False))
flags = []
puzzle_integrity.check_unsolved_counts(listed, flags)
same("and its counts stand while it is unsolved", flags, [])


def faults(change):
    p = copy.deepcopy(listed)
    change(p["preambleGrants"][0], p)
    return " ".join(G.problems(p))


same("refused: one light", "may be a misprinted count" in faults(lambda g, p: g["lights"].pop("1-down")), True)
same("refused: a count the page does not print", "prints no count of 7" in faults(lambda g, p: g["lights"].update({"1-down": 7})), True)
same("refused: no light of the puzzle", "is no light" in faults(lambda g, p: g["lights"].update({"9-down": 7})), True)
same("refused: words beside it, or another grant", "and nothing else" in faults(lambda g, p: g.update(grants=["deletion"])), True)
same("refused: another light over its count", "is not among the lights" in faults(
    lambda g, p: next(e for e in p["entries"] if e["number"] == 3)["clue"].update(enumeration="4")), True)
same("a grant with neither words nor counts is refused as ever", bool(G.problems(page(preambleGrants=[{"grants": ["fullSquares"]}]))), True)

# The preamble is still to be read, and the reading keeps the counted grant.
DROP = {"grants": ["definitionAnywhere"], "words": "A story."}
read_ = G.with_counted(filed, [DROP])
same("the preamble waits to be read, then has been", (G.unread(filed), G.unread({**filed, "preambleGrants": read_}), [g["grants"] for g in read_]),
     (True, False, [["fullSquares"], ["definitionAnywhere"]]))
same("a cloud run's reading of it counts as one", [cloud_burn._preamble_waits(p) for p in ({}, filed, {**filed, "preambleGrants": read_})],
     [True, True, False])
same("the packet says what the counts are", "The counts are of whole words" in "\n".join(solve_packet.preamble_lines(filed)), True)
same("... of no other puzzle", "whole words" in "\n".join(solve_packet.preamble_lines(page())), False)

FILL = {"1-across": "TH/R/E/A/D", "1-down": "TH/I/R/S/T", "2-down": "EBCDE", "3-down": "DFGHI", "4-across": "RXCYG", "5-across": "TPEQI"}


def proved(**change):
    fill = {**FILL, **{k.replace("_", "-"): v for k, v in change.items()}}
    return full_squares.worked_out(filed, {k: v.split("/") if "/" in v else list(v) for k, v in fill.items()})


same("a fill proves the square both answers share", proved(), ([{"x": 0, "y": 0, "holds": "TH"}], None))
for name, change, says in (("the letters cut into two squares nothing crosses", {"1_across": "T/HR/E/A/D", "1_down": "T/HI/R/S/T"}, "another way"),
                           ("an answer of another length", {"1_across": "TH/R/EE/A/D"}, "its clue counts 6"),
                           ("a clash", {"1_across": "TH/R/E/A/P"}, "which no count explains"),
                           ("a light cut that its count does not say", {"2_down": "E/BB/C/D/E"}, "is not over its squares")):
    squares, why = proved(**change)
    same(f"refused: {name}", (squares, says in (why or "")), ([], True))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
