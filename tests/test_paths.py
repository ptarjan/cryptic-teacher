#!/usr/bin/env python3
# A puzzle whose lights follow their own squares (`lightPaths`): puzzle_integrity.check_paths passes a right one and
# refuses a wrong copy, the grid and fill checks read its `cells`, and no other puzzle may carry the keys.
#
#     python3 tests/test_paths.py
import copy
import json
import os
import pathlib
import sys
import tempfile
from types import SimpleNamespace
from unittest import mock

from _check import detailed_below as check, fails

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import apply_solution
import file_archive_org_puzzles
import file_gale_listener
import drawn_art
import file_typed_pages
import gale_listener
import grid_parts
import groups
import paper_notes
import puzzle_integrity as pi
import puzzle_schema
import reconstruct_grid


def entry(cells, solution, **keys):
    return {"direction": "across", "length": len(cells), "position": {"x": cells[0][0], "y": cells[0][1]},
            "cells": [{"x": x, "y": y} for x, y in cells], "clue": {"text": "A clue"}, "solution": solution, **keys}


# Two listed lights of a 4x4 sharing their first square, as a page listing "(a) (1-7-14-12)" prints them.
LISTED = {"id": "listed-1", "dimensions": {"cols": 4, "rows": 4}, "lightPaths": "listed",
          "squareLabels": [[str(4 * y + x + 1) for x in range(4)] for y in range(4)],
          "entries": [entry([(0, 0), (2, 1), (1, 3), (3, 2)], "POST", number=1, label="a", route="1-7-14-12"),
                      entry([(0, 0), (1, 1), (2, 2), (3, 3)], "PLUM", number=2, label="b", route="1-6-11-16")]}

# A bent light and one running off the right edge back in at the left.
LINE = {"id": "line-1", "dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line",
        "squareLabels": [["1", "", "", ""], ["", "", "", ""], ["", "", "", "2"], ["", "", "", ""]],
        "entries": [entry([(0, 0), (1, 0), (1, 1), (2, 1)], "PATH", number=1),
                    entry([(3, 2), (0, 2), (1, 2)], "RUN", number=2)]}


def paths(puzzle):
    flags = []
    pi.check_paths(puzzle, flags)
    return [why for _, _, why in flags]


def changed(puzzle, mutate):
    p = copy.deepcopy(puzzle)
    mutate(p, p["entries"][0], p["entries"][1])
    return p


# Listener 1306's chessboard: no square prints a name, the edges do, and a light is listed by the ends of its runs.
EDGED = {"id": "edged-1", "dimensions": {"cols": 4, "rows": 4}, "lightPaths": "listed", "noNumbers": True,
         "edgeLabels": {"left": {"labels": list("4321")}, "bottom": {"labels": list("abcd")}},
         "entries": [entry([(0, 0), (1, 1), (2, 2), (3, 3)], "PLUM", number=1, label="a4-d1*"),
                     entry([(0, 3), (1, 3), (2, 1), (2, 0)], "POST", number=2, label="a1-b1+c3-c4")]}


def refuses(puzzle, what, needle, mutate):
    said = paths(changed(puzzle, mutate))
    check(f"refuses {what}", any(needle in why for why in said))
    if not any(needle in why for why in said):
        print(f"    said {said}", file=sys.stderr)


for p in (LISTED, LINE, EDGED):
    check(f"{p['id']} passes check_paths", paths(p) == [])
    check(f"{p['id']} has a coherent grid", apply_solution.check_geometry(p) == [])

# An across and a down light of one number may print one label; two lights of one list may not.
for way, passes in (("down", True), ("across", False)):
    said = paths(changed(LINE, lambda p, a, b: (a.update(label="(1)*"), b.update(number=1, direction=way, label="(1)*"))))
    check(f"one label at a light across and one {way}", any("one label" in why for why in said) != passes)

# A stop or a way letter may stand between a light's number and "anag." (Listeners 396 and 422), and no other word.
for said, passes in (("2. anag.", True), ("2B anag.", True), ("2.R", True), ("2.X", False), ("2. over", False), ("2. 9 anag.", False)):
    p = copy.deepcopy(LINE)
    for n, e in enumerate(p["entries"], 1):
        e["label"] = said if n == 2 else str(n)
    check(f"the label {said!r} {'stands' if passes else 'is refused'}",
          any("is not printed at its first square" in why and said in why for why in paths(p)) != passes)


# A square may start one vertical light read up and another read down (Listener 1003's square 26), and no other pair.
def shared(*lights):
    found = apply_solution.check_geometry({"dimensions": {"cols": 1, "rows": 5}, "lightPaths": "line",
                                           "entries": [entry(cells, "ABC", number=n) for n, cells in enumerate(lights, 1)]})
    return any("down lights share it" in why for why in found)


UP, DOWN = [(0, 2), (0, 1), (0, 0)], [(0, 2), (0, 3), (0, 4)]
check("an up light and a down light may start in one square", not shared(UP, DOWN))
check("two down lights may not share a square", shared(DOWN, [(0, 0), (0, 1), (0, 2)]))
check("an up light and a down light may not run over each other", shared(UP, UP[::-1]))


# An unclued light bent round a corner crosses the lights it passes over, in the way it steps there (Listener 1003).
def uncrossed(*unclued):
    found = apply_solution.check_geometry({"dimensions": {"cols": 3, "rows": 3}, "entries": [entry(DOWN3, "ABC", direction="down", number=1)],
                                           "unclued": [{"cells": [{"x": x, "y": y} for x, y in unclued]}]})
    return any("crossing nothing" in why for why in found)


DOWN3 = [(0, 0), (0, 1), (0, 2)]
check("a bent unclued light crosses a down light where it steps across", not uncrossed((2, 2), (2, 1), (1, 1), (0, 1)))
check("it does not where it only steps down", uncrossed((2, 0), (1, 0), (1, 1), (1, 2)))

refuses(LISTED, "the keys without lightPaths", "without lightPaths", lambda p, a, b: p.pop("lightPaths"))
refuses(LISTED, "lightPaths with no cells", "no entry has cells",
        lambda p, a, b: (a.pop("cells"), b.pop("cells")))
refuses(LISTED, "labels of the wrong shape", "needs squareLabels", lambda p, a, b: p["squareLabels"].pop())
refuses(LISTED, "one name on two squares", "names two squares",
        lambda p, a, b: p["squareLabels"][1].__setitem__(0, "1"))
refuses(LISTED, "a label on only some entries", "some entries have a label", lambda p, a, b: b.pop("label"))
refuses(LISTED, "one label twice", "two entries have one label", lambda p, a, b: b.update(label="a"))
refuses(EDGED, "a label whose ends are not the light's", "by the names along the grid's edges", lambda p, a, b: a.update(label="a4-c2"))
refuses(EDGED, "a light with no label", "by the names along the grid's edges", lambda p, a, b: (a.pop("label"), b.pop("label")))
refuses(LISTED, "a square off the board", "is off the 4x4 grid", lambda p, a, b: a["cells"][1].update(x=4))
refuses(LISTED, "a length that is not the cells'", "position and length", lambda p, a, b: a.update(length=3))
refuses(LISTED, "a light with no route", "both its cells and its route", lambda p, a, b: a.pop("route"))
refuses(LISTED, "a route with one number changed", "is not its cells", lambda p, a, b: a.update(route="1-7-15-12"))
refuses(LINE, "a route on a line", "belongs to lightPaths 'listed'", lambda p, a, b: a.update(route="1"))
refuses(LINE, "cells that are the plain run", "just the plain run",
        lambda p, a, b: a.update(entry([(0, 0), (1, 0), (2, 0), (3, 0)], "PATH")))
refuses(LINE, "a square twice in a line", "passes a square twice",
        lambda p, a, b: a["cells"][3].update(x=1, y=0))
refuses(LINE, "a jump", "no step to a neighbouring square", lambda p, a, b: a["cells"][3].update(x=3, y=3))
refuses(LINE, "a number not printed where the light starts", "is not printed at its first square",
        lambda p, a, b: a.update(number=3))

# Without lightPaths the same entries are refused, and a light on a plain puzzle still runs straight.
plain = changed(LISTED, lambda p, a, b: (p.pop("lightPaths"), p.pop("squareLabels")))
check("an unflagged puzzle with cells fails", bool(paths(plain)))
check("a light without cells is the plain run",
      groups.cells({"direction": "down", "position": {"x": 1, "y": 0}, "length": 3}) == [(1, 0), (1, 1), (1, 2)])

held, crossed, problems = apply_solution.check_fill(LISTED, {"1-across": "POST", "2-across": "PLUM"})
check("a fill is laid along the listed squares",
      problems == [] and [held[at]["1-across"] for at in [(0, 0), (2, 1), (1, 3), (3, 2)]] == list("POST"))
_, _, problems = apply_solution.check_fill(LISTED, {"1-across": "POST", "2-across": "SLUM"})
check("two letters for the shared square are refused", bool(problems))
# A light listing one square twice needs the same letter both times.
twice = changed(LISTED, lambda p, a, b: a["cells"][3].update(x=0, y=0))
_, _, problems = apply_solution.check_fill(twice, {"1-across": "POST"})
check("two letters in one light's repeated square are refused", any("passes it twice" in why for why in problems))

# file_typed_pages lays the lights of a grid whose edges join, and those of sloping clues, from the typed bars.
TORUS = ("The grid is a torus, with the top edge joined to the bottom edge and the right edge to the left edge. "
         "All grid entries are of length three.")


def laid(rows, numbers, clues, preamble):
    puzzle, why = file_typed_pages.line_puzzle(rows, numbers, {k: {"text": t, "enumeration": n} for k, (t, n) in clues.items()},
                                               preamble, clues, file_typed_pages.way_labels({"a": clues, "b": clues})[0])
    return puzzle, why, puzzle and {f"{e['number']}-{e['direction']}": groups.cells(e) for e in puzzle["entries"]}


puzzle, why, lights = laid(["b+++", "++++"], {(0, 0): 1}, {"1-across": ("One", "3")}, TORUS)
check("a laid puzzle keeps its page's date, title, setter and bars, and none of the built grid's own lights",
      file_typed_pages.lined({"date": "1950-01-05", "name": "T", "setter": "S", "bars": ["b"], "entries": [1],
                              "unclued": [2], "unnumberedRuns": [3]}, {"entries": [4], "lightPaths": "line"})
      == {"date": "1950-01-05", "name": "T", "setter": "S", "bars": ["b"], "entries": [4], "lightPaths": "line"})
printed = file_typed_pages.line_puzzle(["+++b", "++++"], {(0, 3): 1}, {"1-across": {"text": "One", "enumeration": "2", "asPrinted": True}},
                                       TORUS.replace("three", "two"), {"1-across": ("One", "2")}, {})[0]
check("a laid clue keeps the mark that it is shown as printed", printed["entries"][0]["clue"].get("asPrinted") is True)
check("a light of another length than the preamble's holds the page", puzzle is None and "the preamble gives every light 3" in why)
puzzle, why, lights = laid(["+++b", "++++"], {(0, 3): 1}, {"1-across": ("One", "2")}, TORUS.replace("three", "two"))
check("a light runs over the joined edge", why is None and lights == {"1-across": [(3, 0), (0, 0)]})
check("what it files passes check_paths", why is None and paths({"id": "torus-1", **puzzle}) == [])
puzzle, why, lights = laid(["bb+b", "++++"], {(0, 0): 1}, {"1-across": ("One", "3")}, TORUS)
check("a run too long for the preamble is cut at the frame, whose bar no reader can type", why is None
      and lights == {"1-across": [(0, 0), (1, 0), (2, 0)]})
check("a line with no bar holds the page","no bar or block" in laid(["bbb"], {(0, 0): 1}, {"1-across": ("One", "3")}, TORUS)[1])

# Three rows: across lights pass over the barred central column, and two clues slope from it.
SLOPES = ("In either case the central column is ignored when entering the answer. The answers to Sloping clues are "
          "entered in jumbled form in the given directions.")
ROWS, NUMBERS = ["b+rbb"] * 3, {(0, 0): 1, (0, 2): 2, (1, 0): 3, (2, 0): 4, (2, 2): 5}
CLUES = {"1-across": ("One", "4"), "2-down": ("See preamble", ""), "3-across": ("Three", "4"), "4-across": ("Four", "4"),
         "2-across": ("(2SE) Slopes", "3"), "5-across": ("(5NW) Climbs", "3")}
puzzle, why, lights = laid(ROWS, NUMBERS, CLUES, SLOPES)
check("sloping clues run their count in their direction, the rest over the column", why is None
      and lights["1-across"] == [(0, 0), (1, 0), (3, 0), (4, 0)] and lights["2-down"] == [(2, 0), (2, 1), (2, 2)]
      and lights["2-across"] == [(2, 0), (3, 1), (4, 2)] and lights["5-across"] == [(2, 2), (1, 1), (0, 0)])
check("each is labelled as printed, the label off its words", why is None and [
    (e["label"], e["clue"]["text"]) for e in puzzle["entries"] if e["number"] in (2, 5)]
    == [("2SE", "Slopes"), ("5NW", "Climbs"), ("2D", "See preamble")])
check("they pass check_paths, and the step over the column only on the preamble's word", why is None
      and paths({"id": "slope-1", **puzzle}) == []
      and any("no step" in w for w in paths({"id": "slope-1", **puzzle, "preamble": "Some clues slope."})))
check("a sloping count that leaves the grid holds the page",
      "runs off the grid" in laid(ROWS, NUMBERS, {**CLUES, "5-across": ("(5NW) Climbs", "4")}, SLOPES)[1])
check("a light with no clue holds the page",
      "3-across" in laid(ROWS, NUMBERS, {k: v for k, v in CLUES.items() if k != "3-across"}, SLOPES)[1])

# Lights marked by the clue's number as entered backwards (Listener 1985's 6U and 21R).
BACK = "One of the across lights is reversed, two of the down lights are up."
GRID3, AT3 = ["...", ".#.", "..."], {(0, 0): 1, (0, 2): 2, (2, 0): 3}
MARKED = {"1-across": ("(1R) One", "3"), "3-across": ("Three", "3"), "1-down": ("(1U) Down", "3"), "2-down": ("(2U) Two", "3")}
puzzle, why, lights = laid(GRID3, AT3, MARKED, BACK)
check("a marked light runs from its far end back to its number", why is None
      and lights == {"1-across": [(2, 0), (1, 0), (0, 0)], "3-across": [(0, 2), (1, 2), (2, 2)],
                     "1-down": [(0, 2), (0, 1), (0, 0)], "2-down": [(2, 2), (2, 1), (2, 0)]})
check("its label is the number as printed, off the words, and it passes check_paths", why is None
      and [(e["label"], e["clue"]["text"]) for e in puzzle["entries"]]
      == [("1R", "One"), ("3A", "Three"), ("1U", "Down"), ("2U", "Two")] and paths({"id": "back-1", **puzzle}) == [])
check("marks that are not the preamble's count hold the page",
      "the preamble counts" in laid(GRID3, AT3, {**MARKED, "2-down": ("Two", "3")}, BACK)[1])
check("a U on an across light holds the page",
      "it can turn" in laid(GRID3, AT3, {**MARKED, "1-across": ("(1U) One", "3")}, BACK)[1])
check("a mark set with a space, as the page prints it, is the same mark",
      file_typed_pages.way_labels({"a": MARKED, "b": {**MARKED, "2-down": ("(2 U) Two", "3")}})[0]["2-down"] == (2, "U"))
check("and no difference between the two readers' clues",
      file_typed_pages.closed_marks({"2-down": ("(2 U) Two", "3"), "3-across": ("Three", "3")})
      == file_typed_pages.closed_marks({"2-down": ("(2U) Two", "3"), "3-across": ("Three", "3")}) == {
          "2-down": ("(2U) Two", "3"), "3-across": ("Three", "3")})
check("two readers who mark other clues hold the page",
      "2-down" in file_typed_pages.way_labels({"a": MARKED, "b": {**MARKED, "2-down": ("Two", "3")}})[1])

# file_typed_pages files a page that lists each light's squares from two readers' whole answers.
def reader(a="(1-2-4) Vessel", b="(3, 1) Pronoun"):
    return {"clues": {"a": {"clue": a}, "b": {"clue": b}}, "diagram": {"rows": 2, "columns": 2, "highest_number": 4}}


def filed(one, two, solutions=()):
    return file_typed_pages.listed_puzzle({"one": one, "two": two}, list(solutions))


body, why = filed(reader(), reader(), [["PO", "IT"]])
check("two readers' lists file", why is None and [e["route"] for e in body["entries"]] == ["1-2-4", "3, 1"]
      and [e["solution"] for e in body["entries"]] == ["POT", "IP"])
check("what they file passes check_paths", why is None and paths({"id": "listed-2", **body}) == [])
check("no solution grid files unsolved", [e["solution"] for e in filed(reader(), reader())[0]["entries"]] == [None, None])
check("one reader's number changed holds it", "squares of light a" in filed(reader(), reader(a="(1-2-3) Vessel"))[1])
short = reader(a="(1-2-3) Vessel")
check("lists short of the grid hold it", "do not cover" in filed(short, short)[1])
check("a light with no list holds it", "no list" in filed(reader(), reader(b="Pronoun"))[1])
check("readers' differing words hold it", "differ on clues" in filed(reader(), reader(b="(3, 1) Proverb"))[1])

noted = filed(reader(b="(3, 1) Pronoun (hyphenated)"), {**reader(), "clues": {
    "a": {"clue": "(1-2-4) Vessel"}, "b": {"clue": "(3, 1) Pronoun", "enum": "hyphenated"}}})
check("a note one reader typed as the count and one in the words is one clue",
      noted[1] is None and noted[0]["entries"][1]["clue"]["text"] == "Pronoun (hyphenated)")

last = reader(a="Vessel (1-2-4)")
body, why = filed(last, last)
check("a list in brackets at the clue's end is the light's", why is None and body["entries"][0]["route"] == "1-2-4"
      and body["entries"][0]["clue"]["text"] == "Vessel")


def named_page(names, axes, labels, unclued=""):
    """What a page of three lights files as whose squares have `names`, its lists standing in the readers' labels."""
    page = {"clues": {k: {"clue": k * 3} for k in "abc"}, "labels": dict(zip("abc", labels)),
            "diagram": {"rows": 2, "columns": 3, "highest_number": None}}
    return file_typed_pages.listed_puzzle({"one": page, "two": page}, [],
                                          named={"names": names, "axes": axes, "unclued": unclued})


LETTERED = [["a1", "b1", "c1"], ["a2", "b2", "c2"]], (["a", "b", "c"], ["1", "2"])
body, why = named_page(*LETTERED, ["2 b-c", "a-b", "a 2, 1"])
check("a list with no head is on the row before it", why == "held: the lists do not cover squares b1, c1")
body, why = named_page(*LETTERED, ["1 a-c", "a 2, 1", "2 b-c"], unclued="rows")
check("lists by row and column file",
      why is None and [e["route"] for e in body["entries"]] == ["a1-b1-c1", "a2-a1", "b2-c2"]
      and len(body["unclued"]) == 2 and paths({"id": "named-1", **body}) == [])
check("a list off the axes holds", "no list" in named_page(*LETTERED, ["1 a-d", "a 2, 1", "2 b-c"])[1])
check("a list with no head before it holds", "no list" in named_page(*LETTERED, ["a-c", "a 2, 1", "2 b-c"])[1])
PAIRED = [["Aa", "Ba", "Ca"], ["Ab", "Bb", ""]], (["A", "B", "C"], ["a", "b"])


def paired_page(*texts, labels=("1", "*2")):
    page = {"clues": {str(i): {"clue": t} for i, t in enumerate(texts, 1)}, "labels": {str(i): v for i, v in enumerate(labels, 1)},
            "diagram": {"rows": 2, "columns": 3, "highest_number": None}}
    return file_typed_pages.listed_puzzle({"one": page, "two": page}, [],
                                          named={"names": PAIRED[0], "axes": PAIRED[1], "unclued": ""})


body, why = paired_page("CaAaBb Trifle", "BaAb Box with a lid")
check("squares named with nothing between them open the clue, and a star by its number stays", why is None
      and [(e["route"], e["clue"]["text"]) for e in body["entries"]] == [("Ca-Aa-Bb", "Trifle"), ("Ba-Ab", "* Box with a lid")]
      and paths({"id": "named-2", **body}) == [], str(why))
check("a name the grid has not holds the page", "no list" in paired_page("CbAaBb Trifle", "BaAb Box")[1])


# A reading of fewer than gale_preamble.MIN_WORDS words is no preamble.
AUDIENCE = "Literary audience smiles as minor novelist, Leo Kim, debunks dismal chapters"


def worded_lists(*texts):
    """What a page files as whose two lists, "1 a-c" and "2 a-c", have `texts` for clues."""
    page = {"clues": {k: {"clue": v} for k, v in zip("ab", texts)}, "labels": {"a": "1 a-c", "b": "2 a-c"}, "preamble": AUDIENCE,
            "diagram": {"rows": 2, "columns": 3, "highest_number": None}}
    return file_typed_pages.listed_puzzle({"one": page, "two": page}, [], named={"names": LETTERED[0], "axes": LETTERED[1], "unclued": ""})


body, why = worded_lists("", "")
check("lists with no clue beside them file as a page with no clue list, as the ten writers of Listener 1709", why is None and body["noClueList"] is True
      and [e["clue"] for e in body["entries"]] == [{"lines": []}] * 2
      and pi.no_list_faults({"id": "named-3", "preamble": AUDIENCE, **body}) == [], str(why))
check("  a list with a clue keeps the page a clued one", "noClueList" not in (worded_lists("Trifle", "")[0] or {}))
CODED = [["0X", "1X", "2X"], ["00", "10", "20"]], (["0", "1", "2"], ["X", "0"])
body, why = named_page(*CODED, ["A 0X, 1X, 2X", "B 20, 10", "C 00, 0X"])
check("squares named by two figures file",
      why is None and body["entries"][1]["cells"] == [{"x": 2, "y": 1}, {"x": 1, "y": 1}])

# A light's squares as a person read them off the page stand in for what the readers typed for it.
inside = reader(a="Vessel in 1, 2 and 4")
# A page that prints a row's name before its column's, and its list at either end of the clue.
AFTER = {"names": [["1Nx", "1Ny"], ["1Sx", "1Sy"]], "axes": (["+x", "+y"], ["1N", "1S"]), "unclued": ""}
where = {n: 0 for row in AFTER["names"] for n in row}
for text, squares, words in (("1Nx, 1Sy So cautious", "1Nx-1Sy", "So cautious"), ("Move, droll fellow. 1Nx; 1Sy.", "1Nx-1Sy", "Move, droll fellow."),
                             ("King in\u2014gulled (1Nx1Sy)", "1Nx-1Sy", "King in\u2014gulled"), ("Denied in red (1Nx,1Sy).", "1Nx-1Sy", "Denied in red"),
                             ("1Nx is one square", "", "1Nx is one square"), ("1Nx, 1Sz So cautious", "", "1Nx, 1Sz So cautious")):
    check(f"the named squares of {text!r}", file_typed_pages.names_listed(text, where) == (squares, words))
page = {**reader(a="1Nx, 1Ny, 1Sx Vessel", b="1Sy, 1Nx Pronoun"), "labels": {"a": "A.", "b": "B."}}
body, why = file_typed_pages.listed_puzzle({"one": page, "two": page}, [], named=AFTER)
check("its entries keep the letters their clues are printed under", why is None
      and [(e["label"], e["route"], e["clue"]["text"]) for e in body["entries"]]
      == [("A", "1Nx-1Ny-1Sx", "Vessel"), ("B", "1Sy-1Nx", "Pronoun")] and paths({"id": "listed-3", **body}) == [])
body, why = file_typed_pages.listed_puzzle({"one": inside, "two": inside}, [],
                                           {"a": ("1-2 and 4", None, None)})
check("a seen row gives squares that stand inside the clue",
      why is None and body["entries"][0]["route"] == "1-2 and 4" and body["entries"][0]["length"] == 3)
check("an 'and' between two runs names no square", why is None and paths({"id": "listed-3", **body}) == [])
check("a seen row for a light nobody typed holds it",
      "no reader typed" in file_typed_pages.listed_puzzle({"one": reader(), "two": reader()}, [],
                                                          {"z": ("1-2", None, None)})[1])
check("',-' separates squares", file_typed_pages.SQUARE_LIST.match("22,-32,-4: x")[1] == "22,-32,-4")

# A page that names each light by the two printed numbers it runs between, or by one and a compass point, files as
# line lights off the numbers' places; a chain with no clue of its own files as an unclued light along its typed path.
def named(**clues):
    clues = {"1-4": ("Slope", "3"), "4-3": ("Back", "3"), "2S": ("Down", "3"), **clues}
    return {"clues": {f"{i}-across": {"clue": text, "enum": count} for i, (text, count) in enumerate(clues.values(), 1)},
            "labels": {f"{i}-across": label for i, label in enumerate(clues, 1)},
            "diagram": {"rows": 3, "columns": 3, "highest_number": 4}}


PLACES, CHAIN = {(0, 0): 1, (0, 2): 2, (2, 0): 3, (2, 2): 4}, {"-": [[(1, 0), (0, 1)]]}


def by_name(one=None, two=None, first=(None, PLACES, CHAIN), second=None, solutions=()):
    one = one or named()
    return file_typed_pages.path_puzzle({"one": one, "two": two or one}, {"one": first, "two": second or first}, solutions)


body, why = by_name(solutions=[["PAN", "IOE", "SET"]])
check("lights named by where they run file", why is None and [groups.cells(e) for e in body["entries"]] == [
    [(0, 0), (1, 1), (2, 2)], [(2, 2), (1, 2), (0, 2)], [(2, 0), (2, 1), (2, 2)]]
      and [e["label"] for e in body["entries"]] == ["1-4", "4-3", "2S"])
check("with the solution grid's letters", why is None and [e["solution"] for e in body["entries"]] == ["POT", "TES", "NET"]
      and body["unclued"] == [{"cells": [{"x": 0, "y": 1}, {"x": 1, "y": 0}], "solution": "IA"}])
check("what they file passes check_paths", why is None and paths({"id": "named-1", **body}) == [])
if why is None:
    wrong = copy.deepcopy({"id": "named-1", **body})
    wrong["entries"][0]["label"] = "1-3"
    check("a label whose second number is not at the light's end is flagged", "two ends" in str(paths(wrong)))
check("a square no light and no path has holds it", "no light" in by_name(first=(None, PLACES, {}))[1])
check("one reader's number elsewhere holds it", "differ on the printed numbers" in by_name(
    second=(None, {**PLACES, (2, 2): 3, (2, 0): 4}, CHAIN))[1])
check("one reader's bar holds it", "differ on the grid" in by_name(second=(["...", "..b", "..."], PLACES, CHAIN))[1])
check("a bar shortens a light named by its way, and its count holds it",
      "light 2S has 2 squares" in by_name(first=(["...", "..b", "..."], PLACES, CHAIN))[1])
check("two numbers off a straight line hold it", "straight line" in by_name(
    first=(None, {(0, 0): 1, (0, 2): 2, (2, 0): 3, (1, 2): 4}, CHAIN))[1])
check("a number missing from the typed places holds it", "not 1 to 4" in by_name(
    first=(None, {k: n for k, n in PLACES.items() if n != 3}, CHAIN))[1])
check("one layout alone holds it", "one reader alone" in file_typed_pages.path_puzzle(
    {"one": named(), "two": named()}, {"one": (None, PLACES, CHAIN)})[1])
bent = {**CHAIN, "1-4": [[(0, 0), (1, 1), (2, 1), (2, 2)]]}
check("a typed path stands for a light that bends", "light 1-4 has 4 squares" in by_name(first=(None, PLACES, bent))[1])
plain = {"clues": {"1-across": {"clue": "Slope", "enum": "3"}, "3-up": {"clue": "Up", "enum": "3"}},
         "diagram": {"rows": 3, "columns": 3, "highest_number": 4}}
body, why = by_name(plain, first=(None, PLACES, {"-": [[(1, 1), (1, 2), (2, 2), (2, 1)]]}))
check("a clue under a bare number runs the way of its list", why is None and [
    (e["label"], groups.cells(e), "cells" in e) for e in body["entries"]] == [
        ("1a", [(0, 0), (1, 0), (2, 0)], False), ("3u", [(0, 2), (0, 1), (0, 0)], True)])
ringed = {"clues": {"2-down": {"clue": "Down", "enum": "3"}, "3-across": {"clue": "Along", "enum": "3"},
                    "chain-A": {"clue": "Round"}}, "labels": {"chain-A": "A"}, "preamble": "A chain runs round.",
          "diagram": {"rows": 3, "columns": 3, "highest_number": 3}}
RING = {"-": [[(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0)]]}
body, why = by_name(ringed, first=(None, {(0, 0): 1, (0, 1): 2, (1, 0): 3}, RING))
check("where only the chain winds, a light keeps its number and way", why is None and [
    (e["number"], e["direction"], "label" in e, "cells" in e, e.get("chain")) for e in body["entries"]] == [
        (2, "down", False, False, None), (3, "across", False, False, None), (4, "across", False, True, "open")]
      and body["offGrid"] == [{"label": "A", "clue": {"text": "Round"}}], (body, why))
# a line names two numbers in place of words (Listener 1180), and a path inside a longer one is a word across it (2002)
gaps = {"clues": {"unnumbered-1": {"clue": "And 1-2 a place", "enum": "8"}},
        "preamble": "A chain runs round.", "diagram": {"rows": 3, "columns": 3, "highest_number": 3}}
keyed = {**gaps, "clues": {"50": gaps["clues"]["unnumbered-1"]}}
GAPPED = {"-": [[(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0), (1, 1)], [(2, 0), (2, 1), (2, 2)]]}
NUMBERED = {(0, 0): 1, (0, 1): 2, (1, 0): 3}
body, why = by_name(gaps, keyed, first=(None, NUMBERED, GAPPED))
check("a light a line leaves out is filed, and the word across the chain is unclued", why is None and [
    (e.get("label"), e["clue"], bool(e.get("unnumbered"))) for e in body["entries"]] == [
        ("1-2", {"lines": []}, False), (None, {"lines": []}, True)]
      and body["unclued"] == [{"cells": [{"x": 0, "y": 2}, {"x": 1, "y": 2}, {"x": 2, "y": 2}]}], (body, why))
off = {"one": "Something else entirely is printed here, at length, by one reader.", "two": "A chain runs round the grid."}
torn = [{**gaps, "preamble": off[n]} for n in ("one", "two")]
said = file_typed_pages.path_puzzle(dict(zip(("one", "two"), torn)), dict.fromkeys(("one", "two"), (None, NUMBERED, GAPPED)),
                                    looks={"third": off["two"]})
check("a closer look settles a preamble the two typings differ on", said[1] is None and said[0]["preamble"] == off["two"], said[1])
PAIR = {**CHAIN, "1,3": [[(0, 0), (0, 1), (0, 2)], [(2, 0), (2, 1), (2, 2)]]}
body, why = by_name(named(**{"1 3": ("Two", "3,3")}), first=(None, PLACES, PAIR))
check("one clue under two numbers files its second light with no words of its own", why is None and [
    (e["number"], e["label"], e.get("group"), e["clue"]["text"]) for e in body["entries"][3:]] == [
        (4, "1", ["4-across", "5-across"], "Two"), (5, "3", None, "See 1")], (body, why))
twice = {**PAIR, "3,4": [[(2, 0), (2, 1), (2, 2)], [(2, 2), (1, 2), (0, 2)]]}
body, why = by_name(named(**{"1 3": ("Two", "3,3"), "3 4": ("More", "3,3")}), first=(None, PLACES, twice))
check("a number may be one clue's second light and head another", why is None and [
    f for f in paths({"id": "named-2", **body}) if "one label" in str(f)] == [], (body, why))
check("its counts are its two lights'", "3 and 3 squares" in by_name(named(**{"1 3": ("Two", "3,4")}), first=(None, PLACES, PAIR))[1])
# One answer written through two lights, one after another, has one count, which may tell its words too (Listener 1258).
body, why = by_name(named(**{"1-2 and 3-4": ("Long", "2 words, 6")}))
legs = body["entries"][3:] if why is None else []
check("an answer through two lights files as two linked lights", [
    (e["label"], e.get("group"), groups.cells(e)) for e in legs] == [
        ("1-2", ["4-across", "5-across"], [(0, 0), (1, 0), (2, 0)]), ("3-4", None, [(0, 2), (1, 2), (2, 2)])], (body, why))
check("and its one count is both lights' letters", "its count is (7)" in str(by_name(named(**{"1-2 and 3-4": ("Long", "7")}))[1]))
body, why = by_name(named(**{"1- 2": ("Top", "3")}))
check("a space inside a printed name is no part of it", why is None and body["entries"][3]["label"] == "1-2", why)
# A letter beside a number is a mark of its square and names no light.
marked = {**PLACES, (0, 0): "1 A", (1, 1): "B"}
says = {**named(), "preamble": "The chain starts at A and ends at B."}
body, why = by_name(says, first=(None, marked, CHAIN))
check("a square may print a letter beside its number", why is None and body["squareLabels"] == [
    ["1 A", "", "2"], ["", "B", ""], ["3", "", "4"]] and paths({"id": "named-3", **body}) == [], (body, why))
with tempfile.TemporaryDirectory() as folder:
    lights = pathlib.Path(folder) / "listener-1.one.lights"
    lights.write_text("- 1,0 UR1\n1-4 0,0 D1 R1 DR1\n", encoding="utf-8")
    check("a .lights file reads as squares", file_typed_pages.layout_of(pathlib.Path(folder), 1, ["one", "two"]) == {
        "one": (None, None, {"-": [[(1, 0), (0, 1)]], "1-4": [[(0, 0), (1, 0), (1, 1), (2, 2)]]})})
    grid = pathlib.Path(folder) / "listener-1.one.grid"
    grid.write_text("###\n.r.\n...\n", encoding="utf-8")
    check("beside a .lights file the grid keeps its black outer rows",
          file_typed_pages.layout_of(pathlib.Path(folder), 1, ["one"])["one"][0] == ["###", ".r.", "..."])
    lights.write_text("1-4 0,0 RL1\n", encoding="utf-8")
    check("a run no way names does not read", file_typed_pages.light_paths(lights) is None)
check("pages of number pairs are placed by name, lists of squares are not",
      file_typed_pages.named_paths({"one": {"clues": {"1": {}}, "labels": {"1": "1-28"}}}, {})
      and not file_typed_pages.named_paths({"one": reader()}, {}))

# A direction with an ending the page adds ("9SE-s") still names the square its number is in.
ending = {"dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "squareLabels": [["1", "", ""], ["2", "", ""], ["", "", ""]],
          "entries": [{"number": 1, "direction": "across", "label": "1SE-s", "position": {"x": 0, "y": 0}, "length": 3,
                       "cells": [{"x": n, "y": n} for n in range(3)], "clue": {"text": "A clue"}, "solution": None}]}
check("a direction with an ending names its square", paths(ending) == [], paths(ending))
# On a board a slanting light may be read back to its number; a light that bends may not.
back = {**ending, "board": {"shape": "hex"}, "entries": [{**ending["entries"][0], "label": "1R",
        "position": {"x": 2, "y": 2}, "cells": [{"x": n, "y": n} for n in (2, 1, 0)]}]}
unprinted = lambda p: [f for f in paths(p) if "not printed at its first square" in str(f)]
check("a slanting light of a board may end at its number", unprinted(back) == [], paths(back))
bent = {**back, "entries": [{**back["entries"][0], "cells": [{"x": 2, "y": 1}, {"x": 1, "y": 1}, {"x": 0, "y": 0}]}]}
check("one that bends may not", len(unprinted(bent)) == 1, paths(bent))
ending["entries"][0]["label"] = "2SE-s"
check("but not another number's", any("is not printed at its first square" in str(f) for f in paths(ending)), paths(ending))

# A head with its linked numbers, or "anag.", names the light's own square; heads its group does not link still fail.
ending["entries"][0]["label"] = "1 anag."
check("an anag. head names its square", not any("first square" in str(f) for f in paths(ending)), paths(ending))
ending["entries"][0].update(label="1 and 2", group=["1-across", "2-down"])
check("a linked head names its square", not any("first square" in str(f) for f in paths(ending)), paths(ending))
ending["entries"][0]["label"] = "1 and 3"
check("a head its group does not link fails", any("first square" in str(f) for f in paths(ending)), paths(ending))
ending["entries"][0].update(label="*1")
check("a mark before the number is no part of its square's name", not any("first square" in str(f) for f in paths(ending)), paths(ending))
# A mark alone is the whole name of a light the page numbers so (genius-251's chains, from * to &).
ending["squareLabels"][0][0] = ending["entries"][0]["label"] = "*"
check("a mark alone names its square", not any("first square" in str(f) for f in paths(ending)), paths(ending))
ending["squareLabels"][0][0] = "#"
check("but not another mark's", any("first square" in str(f) for f in paths(ending)), paths(ending))

# A page whose layout is typed as a grid files its answers round their numbers, or its unplaced clues as loose lines.
READING = {"id": "listener-1", "number": 1, "name": "Listener 1", "date": "2000-01-01", "clues": {}, "source": {"url": "https://example.org"}}
RING_TEXT = "Each answer has eight letters and is entered around its number, starting anywhere, in either direction."


def gridded(clues, rows, numbers=None, preamble=None, other=None, loose=()):
    page = {"clues": {k: {"clue": text, "enum": count} for k, (text, count) in clues.items()}, "preamble": preamble}
    layout = {"one": (rows, numbers, {}), "two": (other or rows, numbers, {})}
    return file_typed_pages.grid_puzzle(file_gale_listener, READING, {"one": page, "two": page}, layout, loose)


body, why = gridded({"1": ("Ring", None)}, ["...", "...", "..."], {(1, 1): 1}, RING_TEXT)
check("a clue answered round its number files as a ring", why is None and body.get("startHidden") is True
      and groups.cells(body["entries"][0]) == [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1)]
      and paths(body) == [])
check("a ring with a block in it holds the page", "round 1 are not all open" in gridded(
    {"1": ("Ring", None)}, ["#..", "...", "..."], {(1, 1): 1}, RING_TEXT)[1])
check("a ring's count of another length holds it", "not 8 letters" in gridded(
    {"1": ("Ring", "9")}, ["...", "...", "..."], {(1, 1): 1}, RING_TEXT)[1])
check("a ring whose preamble gives other lengths holds the page", "answers of seven letters" in gridded(
    {"1": ("Ring", None)}, ["...", "...", "..."], {(1, 1): 1},
    RING_TEXT + " Squares round odd numbers are filled with seven- or nine-letter words.")[1])
# The rule of a ring is read from the page: one form, whatever the squares and the way.
BLOCK_TEXT = "Each numbered square is the centre square of a block of nine. Each light, of nine letters, is to be entered in its block"
OPEN, CROSS = ["...", "...", "..."], ["#.#", "...", "#.#"]
for name, rows, numbers, text, rule, first in (
        ("a clockwise cross", CROSS, {(1, 1): 1}, "The four letters are arranged clockwise round the numeral.",
         {"squares": "compass", "way": "clockwise"}, [(1, 0), (2, 1), (1, 2), (0, 1)]),
        ("squares that share a number", ["..", ".."], {(0, 0): 1, (0, 1): 1, (1, 0): 1, (1, 1): 1},
         "A word of four letters must be inserted, in a clockwise direction, in the four like-numbered squares.",
         {"squares": "printed", "way": "clockwise"}, [(0, 0), (1, 0), (1, 1), (0, 1)]),
        ("a block walked by steps", OPEN, {(1, 1): 1}, BLOCK_TEXT + ", in any direction vertically or horizontally but not diagonally.",
         {"centre": "any", "way": "steps"}, [*groups.cells(gridded({"1": ("Ring", None)}, OPEN, {(1, 1): 1}, RING_TEXT)[0]["entries"][0]), (1, 1)]),
        ("a block from its centre", OPEN, {(1, 1): 1},
         BLOCK_TEXT + ", the first letter in the numbered square and the rest around it, in either direction. "
         "The six extreme-most letters on each side make a phrase.", {"centre": "first"},
         [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1), (1, 1)])):
    body, why = gridded({"1": ("Ring", None)}, rows, numbers, text)
    check(f"{name} files by its rule", why is None and body["startHidden"] == rule and paths(body) == []
          and first == groups.cells(body["entries"][0]), (why, body and body["startHidden"]))
SPELLS = BLOCK_TEXT + ". The letters appearing in the numbered squares may be arranged to form: "
NINE = {(1, 1 + 3 * i): i + 1 for i in range(9)}
for words, want in (("NINE OF US", None), ("ALL NINE OK", {"centre": "any", "numbersSpell": "ALL NINE OK"})):
    body, why = gridded({str(n): ("Ring", None) for n in range(1, 10)}, ["." * 27] * 3, NINE, SPELLS + words + ".")
    check(f"what the numbered squares spell is filed where it can fill them: {words}", why is None
          and body["startHidden"] == (want or {"centre": "any"}), (why, body and body["startHidden"]))
EQUAL_TEXT = "Each answer, of eight letters, goes around its number from any square, clockwise or anti-clockwise (an equal number each way)."
body, why = gridded({"1": ("Ring", None), "2": ("Round", None)}, ["." * 6] * 3, {(1, 1): 1, (1, 4): 2}, EQUAL_TEXT)
check("as many answers each way is filed from the preamble", why is None and body["startHidden"] == {"equalWays": True}
      and paths({**body, "preamble": EQUAL_TEXT}) == [], (why, body and body["startHidden"]))
PAIR_TEXT = "Each pair of four-letter answers around a number is entered back to back, one clockwise and the other anticlockwise."
body, why = gridded({"1": ("Ring", None)}, ["b..", "...", "..."], {(1, 1): 1}, PAIR_TEXT)
check("two answers of four run round a number, and the page's bars are kept", why is None and body["startHidden"] == {"pair": True}
      and body["bars"][0] == "b.." and paths({**body, "preamble": PAIR_TEXT}) == [], (why, body))
check("which only a page of four-letter answers says", any("startHidden.pair" in f for f in paths({**body, "preamble": RING_TEXT})))
body, why = gridded({"1": ("Ring", None)}, OPEN, {(1, 1): 1},
                    "Answers have nine letters, one in the central square and the remainder in any way surrounding it.")
check("nine letters that go in any way file by their rule", why is None and body["startHidden"] == {"centre": "any", "way": "any"}, (why, body))
body, why = gridded({"1": ("Ring", None)}, OPEN, {(1, 1): 1}, "Answers have eight letters, which go in any way surrounding the number.")
check("but eight that leave the number's own square empty are held", body is None and "any order" in (why or ""), (why, body))
CROSS_TEXT = "The four letters are arranged clockwise round the numeral. The clues are in groups."
check("a ring page with a titled list waits for .loose",
      ".loose" in gridded({"unnumbered-1": ("Ring", None)}, CROSS, {(1, 1): 1}, CROSS_TEXT)[1])
ring_lines = [{"heading": "Group 1", "clue": {"text": "Ring"}}]
body, why = gridded({"unnumbered-1": ("Ring", None)}, CROSS, {(1, 1): 1}, CROSS_TEXT, loose=[ring_lines, ring_lines])
check("and files its lines", why is None and body["looseClues"] and body["offGrid"] == ring_lines
      and body["entries"][0]["clue"] == {"lines": []} and paths(body) == [], why)
LOOSE = {"unnumbered-1": ("First", "3"), "unnumbered-2": ("Second", "3"), "unnumbered-3": ("Third", "3"), "unnumbered-4": ("Fourth", "3")}
SQUARE = ["...", ".#.", "..."]
body, why = gridded(LOOSE, SQUARE)
check("clues with no place file as loose lines", why is None and body["looseClues"] is True and len(body["offGrid"]) == 4
      and all(e["clue"] == {"lines": []} for e in body["entries"]) and pi.loose_faults(body) == [])
# A chain of words clued at every other one (Listener 1314): its numbers are no light's, and as many lights go unclued.
CHAIN_TEXT = "Clues are given to alternate words only in the chain. The first three letters of each are to be entered across."
chain_lines = [{"heading": "CHAIN WORDS", "label": "701", "clue": {"text": "First"}}]
CHAIN = {"701": ("First", None), "1-down": ("Down", "3"), "2-down": ("Again", "3")}
CHAIN_AT = {(0, 0): 1, (0, 2): 2}
body, why = gridded(CHAIN, SQUARE, CHAIN_AT, CHAIN_TEXT, loose=[chain_lines, chain_lines])
check("a chain's clues are lines, each for one light and the unclued one after it", why is None and body["offGrid"] == chain_lines
      and [e["direction"] for e in body["entries"] if e["clue"] == {"lines": []}] == ["across", "across"]
      and pi.loose_faults(body) == [], why)
check("a chain with a clue too many holds the page", "make 4" in gridded(
    {**CHAIN, "703": ("Second", None)}, SQUARE, CHAIN_AT, CHAIN_TEXT,
    loose=[[*chain_lines, {"label": "703", "clue": {"text": "Second"}}]] * 2)[1])
check("a line too many for the lights holds the page",
      "clue lines" in gridded({**LOOSE, "unnumbered-5": ("Fifth", "3")}, SQUARE)[1])
check("a count no light has holds it", "lengths" in gridded({**LOOSE, "unnumbered-4": ("Fourth", "4")}, SQUARE)[1])
check("readers' differing grids hold it", "differ" in gridded(LOOSE, SQUARE, other=["...", "...", "..."])[1])
check("a list whose preamble says it has groups waits for .loose", ".loose" in gridded(
    LOOSE, SQUARE, preamble="The clues are in two groups.")[1])
lined = [{"heading": "Group 1", "clue": {"text": text, "enumeration": "3"}} for text in ("First", "Second", "Third", "Fourth")]
body, why = gridded(LOOSE, SQUARE, preamble="The clues are in two groups.", loose=[lined, lined])
check("and files the lines of it", why is None and body["offGrid"] == lined)

# One numbered list with no Across or Down (Listener 3816): a bare number is the light that starts there, and the page's order is kept.
ONEWAY = ["..#", "#..", "..."]   # each number starts one light: 1a, 2d, 3a, 4d, 5a
LISTED_AS = {"2": ("Second", "3"), "1": ("First", "2"), "3": ("Third", "2"), "5": ("Fifth", "3"), "4": ("Fourth", "2")}
body, why = gridded(LISTED_AS, ONEWAY)
check("one list under bare numbers files on its lights, as one group in the page's order", why is None
      and body["clueGroups"] == [{"lights": ["2-down", "1-across", "3-across", "5-across", "4-down"]}]
      and {f"{e['number']}-{e['direction']}": e["clue"]["text"] for e in body["entries"]} == {
          "1-across": "First", "2-down": "Second", "3-across": "Third", "4-down": "Fourth", "5-across": "Fifth"}, (why, body))
flags = []
pi.check_clue_groups({"id": "one-list", **(body or {})}, flags)
check("and the group holds every light once", flags == [], flags)
named_ways = {"1-across": ("First", "2"), "2-down": ("Second", "3"), "3-across": ("Third", "2"), "4-down": ("Fourth", "2"), "5-across": ("Fifth", "3")}
body, why = gridded(named_ways, ONEWAY)
check("clues typed under Across and Down are no group", why is None and "clueGroups" not in body, why)
BOTH = {"1-down": ("Down", "3"), "1-across": ("Along", "3"), "3": ("Third", "3"), "2": ("Second", "3")}
body, why = gridded(BOTH, SQUARE)
check("a number of two lights is typed under each, among the bare ones", why is None
      and body["clueGroups"] == [{"lights": ["1-down", "1-across", "3-across", "2-down"]}], why)
check("and holds the page where it is bare", "any of ['1-across', '1-down']" in str(gridded(
    {"1": ("Along", "3"), "2": ("Second", "3"), "3": ("Third", "3")}, SQUARE)[1]))
check("so does a number that starts no light", "clue 9 of one list with no Across or Down is at no light" in str(gridded(
    {**{k: c for k, c in LISTED_AS.items() if k != "4"}, "9": ("Fourth", "2")}, ONEWAY)[1]))


def storied(cut):
    """Why grid_puzzle holds an open page whose two readers typed one story whole, and one of whom typed `cut` from it by number."""
    story = [[{"noAnswer": True, "clue": {"text": "We sailed off in a battered old 1 (3) and met a 2 (4) at sea."}}]] * 2
    page = {"one": {"clues": {"1": {"clue": "We sailed off in a battered old 1", "enum": "3"}}, "preamble": "Some quite other words."},
            "two": {"clues": {"1": {"clue": "We sailed off in a battered old 1", "enum": "3"}, "1-2": {"clue": cut, "enum": "4"}},
                    "preamble": "Some quite other words."}}
    return file_typed_pages.grid_puzzle(file_gale_listener, READING, page, dict.fromkeys(page, (["...."] * 4, None, {})), story,
                                        ("The lights run either way.", "either"))[1]


check("what readers cut from a story under its numbers is that story again", "has not the words" in (storied("1 and met a 2 at sea.") or ""),
      storied("1 and met a 2 at sea."))
check("and words the story has not hold the page", "typed at ['1-2'] is not in the .loose lines" in (storied("and met a 2 ashore") or ""))


def unprinted_page(*missing):
    """grid_puzzle of ONEWAY's named clues, whose reader n types 4-down as having no clue where `missing`[n] says so."""
    typed = {name: {"clues": {k: {"missing": True} if k == "4-down" and gone else {"clue": text, "enum": count}
                              for k, (text, count) in named_ways.items()}} for name, gone in zip(("one", "two"), missing)}
    return file_typed_pages.grid_puzzle(file_gale_listener, READING, typed, dict.fromkeys(typed, (ONEWAY, None, {})))


body, why = unprinted_page(True, True)
check("a light the page prints with no clue files as one with none", why is None
      and {f"{e['number']}-{e['direction']}": e["clue"] for e in body["entries"]}["4-down"] == {"missing": True}, (why, body))
check("but not on one reader's word", unprinted_page(True, False)[1] is not None)


def filed_grid(marks):
    """(the puzzle file_lists would write, its verdict) of a page two readers typed as ONEWAY, whose marks were read as `marks`."""
    seen, said = [], {"clues": {k: {"clue": text, "enum": count} for k, (text, count) in LISTED_AS.items()}}
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        for name in ("one", "two"):
            (folder / f"listener-1.{name}.json").write_text(json.dumps(said), encoding="utf-8")
            (folder / f"listener-1.{name}.grid").write_text("\n".join(ONEWAY) + "\n", encoding="utf-8")
        with mock.patch.multiple(gale_listener, index=lambda **kw: [], load_ledger=lambda store: {}, page_files=lambda saved: []), \
                mock.patch.object(file_archive_org_puzzles, "held_dates", lambda series: {}), \
                mock.patch.multiple(file_typed_pages, seen_marks=lambda: {"listener-1": marks}, unread_reading=lambda *a: dict(READING),
                                    write_checked=lambda tool, series, puzzle, *a: (seen.append(puzzle), ("files", puzzle))[1]):
            file_typed_pages.file_lists(SimpleNamespace(lists=folder, boards=None, listed=[1], file=False, show=None, looks=None, out=folder / "out"))
        return (seen or [None])[0], json.loads((folder / "out").read_text(encoding="utf-8"))["result"]


body, why = filed_grid([file_typed_pages.read_marks('5 "*", 9 shaded')] * 2)
check("the squares a typed grid marks are filed with it", why == "files" and body["clueGroups"] and body["marked"] == [
    {"x": 1, "y": 1, "text": "*"}, {"x": 2, "y": 2, "shaded": True}], (why, body))
check("one reading of them holds the page", "marks squares" in filed_grid([{5: {}}])[1])
check("so does a square the grid has not", "the grid has not" in filed_grid([{10: {}}] * 2)[1])


# The net of a cube whose clues list their squares by the names at its edges: each reader types the faces as .parts.
NET_ROWS = ["##..####"] * 2 + ["........"] * 2 + ["..######"] * 2
NET_FACES = [(2, 0), (0, 2), (2, 2), (4, 2), (6, 2), (0, 4)]
NET_NAMED = {"names": [["" if ch == "#" else "abcdefgh"[x] + str(y + 1) for x, ch in enumerate(row)] for y, row in enumerate(NET_ROWS)],
             "axes": (list("abcdefgh"), list("123456")), "unclued": ""}
NET_PARTS = "".join(f"part {x} {y} 2 2 Face {n} | nothing\n" for n, (x, y) in enumerate(NET_FACES, 1)) + "paper white\nsolid net\n"


def filed_net(parts=(NET_PARTS, NET_PARTS), rows=NET_ROWS, numbers=""):
    """(the puzzle file_lists would write, its verdict) of that page, its two readers' .parts as given."""
    seen, squares = [], [name for row in NET_NAMED["names"] for name in row if name]
    said = {"preamble": "The diagram forms a cube when folded along the dotted lines.", "diagram": {"rows": 6, "columns": 8, "highest_number": None},
            "clues": {k: {"clue": ", ".join(squares[i::6]) + " Words of a clue", "enum": "4"} for i, k in enumerate("ABCDEF")}}
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        for name, told in zip(("one", "two"), parts, strict=True):
            for kind, text in (("json", json.dumps(said)), ("grid", "\n".join(rows) + "\n"), ("parts", told), ("numbers", numbers)):
                (folder / f"listener-1.{name}.{kind}").write_text(text, encoding="utf-8")
        with mock.patch.multiple(gale_listener, index=lambda **kw: [], load_ledger=lambda store: {}, page_files=lambda saved: []), \
                mock.patch.object(file_archive_org_puzzles, "held_dates", lambda series: {}), \
                mock.patch.multiple(file_typed_pages, seen_names=lambda: {"listener-1": NET_NAMED}, unread_reading=lambda *a: dict(READING),
                                    write_checked=lambda tool, series, puzzle, *a: (seen.append(puzzle), ("files", puzzle))[1]):
            file_typed_pages.file_lists(SimpleNamespace(lists=folder, boards=None, listed=[1], file=False, show=None, looks=None, out=folder / "out"))
        return (seen or [None])[0], json.loads((folder / "out").read_text(encoding="utf-8"))["result"]


body, why = filed_net()
check("a net whose clues list their squares files with its six faces", why == "files" and body["solid"] == "net" and len(body["numberedParts"]) == 6
      and body["lightPaths"] == "listed" and body["squareLabels"][0][2] == "c1" and body["blank"][0] == "oo..oooo", (why, body))
check("its clues keep the letters they are printed under", why == "files" and [e.get("label") for e in body["entries"]] == list("ABCDEF"))
check("the checks pass it", why == "files" and paths({"id": "listed-net", **body}) == [], body and paths({"id": "listed-net", **body}))
unfolded = NET_PARTS.replace("part 6 2", "part 6 0")
check("faces off the typed grid hold it", "in no part" in filed_net((unfolded, unfolded))[1], filed_net((unfolded, unfolded))[1])
check("readers who type other faces hold it", "two readers" in filed_net((NET_PARTS, unfolded))[1])
shifted = ["....####", *NET_ROWS[1:]]
check("a grid that is not the named one holds it", "squares are named" in filed_net(rows=shifted)[1])
check("so does a number printed in a square no list names", "print something" in filed_net(numbers="7 0 2\n")[1])
five = NET_PARTS.replace("part 6 2 2 2 Face 5 | nothing\n", "").replace("part 4 2 2 2", "part 4 2 4 2")
check("faces that fold to no cube are refused by the checks", any("fold to a cube" in str(f) for f in paths({"id": "listed-net", **filed_net((five, five))[0]})))

# The layers of a solid, each with the same letters at its edges: a clue's squares are those of the layer it is headed with.
def shelves(down, lists):
    """What listed_puzzle makes of two layers, two squares by two, whose clues a, b, ... list `lists`."""
    with tempfile.TemporaryDirectory() as tmp:
        table = pathlib.Path(tmp) / "names.tsv"
        table.write_text(f"page\tgrid\tacross\tdown\tunclued\tlooked\nlistener-1\t../#./../..\ta b\t{down}\t\ta look\n", encoding="utf-8")
        named = file_typed_pages.seen_names(table)["listener-1"]
    page = {"preamble": "The two shelves are placed one above the other.", "diagram": {"rows": 2, "columns": 2, "highest_number": None},
            "labels": {k: k.upper() + "." for k in lists}, "clues": {k: {"clue": f"{said} Words of a clue", "enum": str(len(said.split()))} for k, said in lists.items()}}
    page["clues"]["b"]["enum"] = "4, hyphen"
    return file_typed_pages.listed_puzzle({"one": page, "two": page}, [], named=named)


SHELF_LISTS = {"a": "af, bg, bf", "b": "bg, af, bf, ag", "c": "ag, af, bf"}
SHELF_DOWN = "Shelf 1 = A-A: f g; Shelf 2 = B-C: f g"
body, why = shelves(SHELF_DOWN, SHELF_LISTS)
check("layers with the same letters file", why is None and [[(c["x"], c["y"]) for c in e["cells"]] for e in body["entries"]] == [
    [(0, 0), (1, 1), (1, 0)], [(1, 3), (0, 2), (1, 2), (0, 3)], [(0, 3), (0, 2), (1, 2)]], (why, body))
check("their clues are grouped by layer", body["clueGroups"] == [
    {"heading": "Shelf 1", "lights": ["1-across"]}, {"heading": "Shelf 2", "lights": ["2-across", "3-across"]}])
check("a count that says hyphen stays in the clue's words", body["entries"][1]["clue"] == {"text": "Words of a clue (4, hyphen)"}, body["entries"][1]["clue"])
SHELVES = {"id": "listed-layers", **body, "solid": "layers", "numberedParts": [
    {"name": f"Shelf {n + 1}", "x": 0, "y": 2 * n, "cols": 2, "rows": 2, "prints": "nothing"} for n in (0, 1)]}
check("the checks pass it", paths(SHELVES) == [] and grid_parts.faults(SHELVES, {}) == [], (paths(SHELVES), grid_parts.faults(SHELVES, {})))
check("without the layers a name on two squares is refused", any("names two squares" in str(f) for f in paths(
    {k: v for k, v in SHELVES.items() if k not in ("solid", "numberedParts")})))
twice = copy.deepcopy(SHELVES)
twice["squareLabels"][1][1] = "bf"
check("so is a name twice in one layer", any("names two squares" in str(f) for f in paths(twice)))
moved = copy.deepcopy(SHELVES)
moved["entries"][0]["cells"][0]["y"] = 2
check("a light in two layers is refused", any("not wholly in the one layer" in f for f in grid_parts.faults(moved, {})))
headless = copy.deepcopy(SHELVES)
headless["clueGroups"][0]["heading"] = "Shelf 9"
check("so is a list headed with no layer", any("headed with each layer's name" in f for f in grid_parts.faults(headless, {})))
check("a square a layer's own clues leave out holds it", "do not cover" in shelves(SHELF_DOWN, {**SHELF_LISTS, "a": "af, bf"})[1])
check("so does a clue under no layer", "under no layer" in shelves("Shelf 1 = A-A: f g; Shelf 2 = B-B: f g", SHELF_LISTS)[1])
check("and layers out of the clues' order", "do not follow" in shelves("Shelf 1 = B-C: f g; Shelf 2 = A-A: f g", SHELF_LISTS)[1])

# A reader's page loads whole or as the bare object, and one that does not read is named, not counted as absent.
with tempfile.TemporaryDirectory() as tmp:
    page, said = pathlib.Path(tmp) / "listener-1.one.json", {"clues": {"a": {"clue": "x"}}}
    for shape in (said, {"text": f"Here it is: {json.dumps(said)}"}):
        page.write_text(json.dumps(shape), encoding="utf-8")
        check("a typed page loads in either shape", file_typed_pages.typed_answers(page) == said)
    for broken in ("{", '{"text": "nothing there"}', "[]"):
        page.write_text(broken, encoding="utf-8")
        try:
            why = file_typed_pages.typed_answers(page)
        except ValueError as err:
            why = str(err)
        check("one that does not read is refused by name", "listener-1.one.json does not read" in str(why), why)
    check("no file is no reader", file_typed_pages.typed_answers(page.with_name("none.json")) == {})

# The squares a page outlines file as `marked` from two readings that agree.
body, why = file_typed_pages.listed_puzzle({"one": reader(), "two": reader()}, [], marks=[{1: {}, 4: {}}] * 2)
check("two agreeing readings file the marked squares",
      why is None and body["marked"] == [{"x": 0, "y": 0}, {"x": 1, "y": 1}] and paths({"id": "marked-1", **body}) == [])
check("one reading of the marks holds it", "marks squares" in file_typed_pages.listed_puzzle(
    {"one": reader(), "two": reader()}, [], marks=[{1: {}}])[1])
check("readings that differ hold it", "marks squares" in file_typed_pages.listed_puzzle(
    {"one": reader(), "two": reader()}, [], marks=[{1: {}}, {2: {}}])[1])
off = []
pi.check_extra_cells({**LISTED, "marked": [{"x": 99, "y": 0}]}, off)
check("a marked square off the grid is flagged", any("marked square" in why for *_, why in off))


def mark_faults(*marked):
    """(the CELLS faults, the schema's faults) of LISTED with `marked`."""
    flags = []
    pi.check_extra_cells({**LISTED, "marked": list(marked)}, flags)
    schema = puzzle_schema.validate(puzzle_schema.order({**LISTED, "marked": list(marked)}))
    return [why for *_, why in flags], [why for why in schema if "marked" in why]


starred, tinted = {"x": 0, "y": 0, "text": "*"}, {"x": 1, "y": 1, "shaded": True}
check("a square with a printed mark passes", mark_faults(starred) == ([], []))
check("a shaded square passes", mark_faults(tinted) == ([], []))
check("a square listed twice is flagged", "listed twice" in str(mark_faults(starred, {"x": 0, "y": 0, "shaded": True})[0]))
check("an empty text is flagged", "empty text" in str(mark_faults({**starred, "text": " "})[0]))
check("a printed mark off the board is flagged", "not a white square" in str(mark_faults({**starred, "x": 99})[0]))
check("a shaded square off the board is flagged", "not a white square" in str(mark_faults({**tinted, "y": 99})[0]))
check("a text over three characters is refused", "does not match" in str(mark_faults({**starred, "text": "ABCD"})[1]))
check("shaded false is refused", mark_faults({**tinted, "shaded": False})[1])
check("a square that may be shaded passes", mark_faults({**tinted, "shaded": "unsure"}) == ([], []))

one, two = map(file_typed_pages.read_marks, ('1 shaded, 2 shaded?, 3 shaded?, 4 shaded?', '1 shaded, 2 shaded, 3 shaded?'))
merged, why = file_typed_pages.marked_squares([one, two], 2, 2)
check("shading either reader is unsure of is unsure", why is None and [m["shaded"] for m in merged] == [True] + ["unsure"] * 3)
check("shading one is sure of and the other has not holds it",
      "marks squares" in file_typed_pages.marked_squares([{1: {"shaded": True}}, {}], 2, 2)[1])
check("an outline is no shading in doubt",
      "marks squares" in file_typed_pages.marked_squares([{1: {}}, {1: {"shaded": "unsure"}}], 2, 2)[1])

row = file_typed_pages.read_marks('1 "*", 2 shaded, 3 "A" shaded, 4')
body, why = file_typed_pages.listed_puzzle({"one": reader(), "two": reader()}, [], marks=[row, row])
check("typed marks file their keys", why is None and body["marked"] == [
    {"x": 0, "y": 0, "text": "*"}, {"x": 1, "y": 0, "shaded": True},
    {"x": 0, "y": 1, "text": "A", "shaded": True}, {"x": 1, "y": 1}])
check("readings whose text differs hold it", "marks squares" in file_typed_pages.listed_puzzle(
    {"one": reader(), "two": reader()}, [], marks=[{1: {"text": "A"}}, {1: {"text": "B"}}])[1])
check("a typed circle's key", file_typed_pages.read_marks('1 circle, 2 shaded circle, 3') == {
    1: {"circle": True}, 2: {"shaded": True, "circle": True}, 3: {}})
check("a typed stroke's key", file_typed_pages.read_marks('1 stroke \\, 2 shaded stroke /, 3') == {
    1: {"stroke": "\\"}, 2: {"shaded": True, "stroke": "/"}, 3: {}})
struck = {"x": 0, "y": 0, "stroke": "\\"}
check("a square struck across passes", mark_faults(struck) == ([], []))
check("a stroke that is no line is refused", mark_faults({**struck, "stroke": "x"})[1] != [])
check("an upright and a level stroke split their squares", file_typed_pages.read_marks("1 stroke | split, 2 stroke - split, 3 stroke -") == {
    1: {"stroke": "|", "split": True}, 2: {"stroke": "-", "split": True}, 3: {"stroke": "-"}}
    and all(mark_faults({**struck, "stroke": s, "split": True}) == ([], []) for s in "|-"))
check("a stroke that parts its square in halves", file_typed_pages.read_marks("1 stroke / split, 2 stroke \\ split circle") == {
    1: {"stroke": "/", "split": True}, 2: {"stroke": "\\", "split": True, "circle": True}} and mark_faults({**struck, "split": True}) == ([], []))
check("a split square has a stroke and no text", all("is split" in str(mark_faults(bad)[0]) for bad in (
    {"x": 0, "y": 0, "split": True}, {**struck, "split": True, "text": "A"})))
check("a struck black square is flagged", "than a text" in str(mark_faults(
    {"x": 1, "y": 0, "text": "*", "black": True, "stroke": "/"})[0]))
for bad in ("1, 1", '1 "ABCD"', '1 ""', "1 tinted", "1 black", '1 "A" shaded black', "1 stroke", "1 stroke x", "1 split", "1 dot", "1 dot up"):
    try:
        file_typed_pages.read_marks(bad)
        check(f"a row of marks {bad!r} is refused", False)
    except ValueError:
        check(f"a row of marks {bad!r} is refused", True)

# A label may be printed in round brackets, and still says the light's own number.
def labelled(label):
    return str(paths({**LINE, "entries": [{**e, "label": label if e["number"] == 1 else "2"} for e in LINE["entries"]]}))


check("a label in round brackets says its own number", all("is not printed" not in labelled(said) for said in ("(1 anag.)", "1 anag.", "(1)")))
check("reference marks after the brackets are no part of it", all("is not printed" not in labelled(said) for said in ("(1)***", "(1B)*", "(1 anag.)*")))
check("nor do they make another light's label this one's", all("is not printed" in labelled(said) for said in ("(2)***", "(2 anag.)*")))
check("a note before the number leaves it the light's own", all("is not printed" not in labelled(said) for said in ("Anag. 1", "(Anag. 1)", "Rev. 1")))
check("nor is it another light's, or any other word", all("is not printed" in labelled(said) for said in ("Anag. 2", "(Anag. 2)", "Anag. 1, 7", "Aged. 1")))
check("another light's in brackets does not", all("is not printed" in labelled(said) for said in ("(2 anag.)", "(1 anag. 7)")))

check("nor a way letter in square brackets, nor a mark inside the round ones",
      all("is not printed" not in labelled(said) for said in ("(1[R])", "1[R]", "(1*)", "(1[R]*)", "(1[R])*")))
check("which leave another number, or brackets that do not close, refused",
      all("is not printed" in labelled(said) for said in ("(2[R])", "(2*)", "(1[R)", "(1R])", "(1[R]]", "(*)")))

# A small dot in a corner is about the light that runs that way: (0, 0) of DOTTED has one each way, (1, 0) no down light.
DOTTED = {"id": "x-1", "dimensions": {"cols": 3, "rows": 2}, "bars": [".b.", "..."], "entries": [
    {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"text": "a"}},
    {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 2, "clue": {"text": "b"}}]}


def dot_faults(mark):
    flags = []
    pi.check_extra_cells({**DOTTED, "marked": [mark]}, flags)
    return str([why for *_, why in flags])


check("a typed dot's keys", file_typed_pages.read_marks("1 dot across, 2 shaded dot down, 3 dot across down") == {
    1: {"dots": ["across"]}, 2: {"shaded": True, "dots": ["down"]}, 3: {"dots": ["across", "down"]}})
check("a dot for each light of a square passes", dot_faults({"x": 0, "y": 0, "dots": ["across", "down"]}) == "[]")
check("a dot for a way the square has no light in is flagged", "a dot for its light down" in dot_faults({"x": 1, "y": 0, "dots": ["down"]}))
check("a dot on a black square is flagged", "than a text" in dot_faults({"x": 1, "y": 1, "text": "*", "black": True, "dots": ["across"]})
      and "not a white square" in dot_faults({"x": 1, "y": 1, "dots": ["across"]}))
check("a dot beside a text in its corner is flagged", "share a corner" in dot_faults({"x": 0, "y": 0, "text": "*", "dots": ["across"]}))
check("a dot no light way is named for is refused", mark_faults({"x": 0, "y": 0, "dots": []})[1] != [])

# A black square may have a text printed in it, and says it is black; no other mark goes on one. (1, 0) of LISTED is black.
arrow = {"x": 1, "y": 0, "text": "↘", "black": True}
check("a text in a black square passes", mark_faults(arrow) == ([], []))
check("a text in a black square that does not say so is flagged",
      "not a white square" in str(mark_faults({"x": 1, "y": 0, "text": "↘"})[0]))
check("a shaded black square is flagged", "than a text" in str(mark_faults({**arrow, "shaded": True})[0]))
check("an outlined black square is flagged", "than a text" in str(mark_faults({"x": 1, "y": 0, "black": True})[0]))
check("a white square said to be black is flagged", "not a black square" in str(mark_faults({**arrow, "x": 0})[0]))
check("a black square off the board is flagged", "not a black square" in str(mark_faults({**arrow, "x": 99})[0]))
check("black false is refused", "must be true" in str(mark_faults({**arrow, "black": False})[1]))
check("a typed black square's keys", file_typed_pages.read_marks('1 "↘" black, 2') == {
    1: {"text": "↘", "black": True}, 2: {}})

# A dotted line is drawn between two white squares, never on a bar. LISTED's (2, 1) is over (2, 2), and right of it black.
def dotted_faults(*rows, **keys):
    """(the CELLS faults, the schema's faults) of LISTED with `dotted` as `rows`."""
    flags, puzzle = [], {**LISTED, "dotted": list(rows), **keys}
    pi.check_extra_cells(puzzle, flags)
    return ([why for *_, why in flags],
            [why for why in puzzle_schema.validate(puzzle_schema.order(puzzle)) if "dotted" in why])


check("a dotted line passes", dotted_faults("....", "..b.", "....", "....") == ([], []))
check("a dotted line beside a bar passes",
      dotted_faults("....", "..b.", "....", "....", bars=["....", ".b..", "....", "...."])[0] == [])
check("a dotted line on a bar is flagged", "is a bar" in str(
    dotted_faults("....", "..b.", "....", "....", bars=["....", "..+.", "....", "...."])[0]))
check("a dotted line beside a black square is flagged",
      "two white squares" in str(dotted_faults("....", "..r.", "....", "....")[0]))
check("a dotted line on the grid's edge is flagged",
      "own edge" in str(dotted_faults("....", "....", "....", "...b")[0]))
check("a dotted line of another shape is flagged", all("4 rows of 4" in str(dotted_faults(*rows)[0]) for rows in (
    ("....", "..b.", "...."), ("....", "..b", "....", "...."))))
check("no dotted line at all is flagged", "has no line" in str(dotted_faults(*["...."] * 4)[0]))
check("another character is refused", "does not match" in str(dotted_faults("....", "..x.", "....", "....")[1]))


def dashed_faults(*rows, bars=("....", "..+.", "....", "....")):
    """The faults of LISTED with those `bars` and `dashedBars` as `rows`."""
    return pi.dashed_faults({**LISTED, "bars": list(bars), "dashedBars": list(rows)})


check("a dashed bar is one of the bars", dashed_faults("....", "..b.", "....", "....") == [])
check("a dashed line that is no bar is flagged", "not in `bars`" in str(dashed_faults("....", ".r..", "....", "....")))
check("dashed bars of another shape, or none, are flagged", "4 rows of 4" in str(dashed_faults("....")) and "no bar" in str(dashed_faults(*["...."] * 4)))
dashed = {**LISTED, "bars": ["....", "..+.", "....", "...."], "dashedBars": ["....", "..b.", "....", "...."]}
check("the schema knows them", not [why for why in puzzle_schema.validate(puzzle_schema.order(dashed)) if "dashed" in why])

edges = file_typed_pages.read_dotted("1 below, 2 right, 2 below")
check("two agreeing readings give the dotted line",
      file_typed_pages.dotted_rows([edges, edges], 2, 2) == (["b+", ".."], None))
check("one reading of the line, two that differ, or a square off the grid hold the page", all(
    file_typed_pages.dotted_rows(r, 2, 2)[0] is None and file_typed_pages.dotted_rows(r, 2, 2)[1].startswith("held")
    for r in ([edges], [edges, {(1, "below")}], [{(5, "below")}] * 2)))
for bad in ("", "1", "1 above", "1 below, 1 below", "1 below,"):
    try:
        file_typed_pages.read_dotted(bad)
        check(f"a row of dotted edges {bad!r} is refused", False)
    except ValueError:
        check(f"a row of dotted edges {bad!r} is refused", True)
check("every typed dotted line has two agreeing readings", all(
    len(r) == 2 and r[0] == r[1] for r in file_typed_pages.seen_dotted().values()))

# A blank area lies on black cells, a drawn line on the grid.
def shape_faults(**keys):
    """(the CELLS faults, the schema's faults) of LISTED with `keys`."""
    flags, puzzle = [], {**LISTED, **keys}
    pi.check_extra_cells(puzzle, flags)
    return ([why for _, _, why in flags],
            [why for why in puzzle_schema.validate(puzzle_schema.order(puzzle)) if any(k in why for k in keys)])


check("a blank area on a black cell passes", shape_faults(blank=[".o..", "....", "....", "...."]) == ([], []))
check("a blank cell on a white square is flagged",
      "white square" in str(shape_faults(blank=["....", "..o.", "....", "...."])[0]))
check("a blank area of another shape, or of no cell, is flagged",
      "4 rows of 4" in str(shape_faults(blank=["..o."])[0]) and "no cell" in str(shape_faults(blank=["...."] * 4)[0]))
check("a drawn line on the grid passes", shape_faults(drawn=[{"points": [[0, 0.5], [4, 4]], "dashed": True}]) == ([], []))
check("a drawn line off the grid is flagged",
      "off the grid" in str(shape_faults(drawn=[{"points": [[0, 0], [14.1, 1]]}])[0]))
check("a frame printed beside the grid passes, and says how far out it runs",
      shape_faults(drawn=[{"points": [[4.5, 0], [5.5, 0], [5.5, 4], [4.5, 4], [4.5, 0]]}]) == ([], [])
      and drawn_art.runs_out({**LISTED, "drawn": [{"points": [[-1, 0], [5.5, 4]]}]}, set()) == {"right": 1.5, "left": 1})
check("a drawn line of one point is a dot", shape_faults(drawn=[{"points": [[1, 1]]}]) == ([], []))
check("a dashed dot is flagged, and no point at all refused",
      "dashed" in str(shape_faults(drawn=[{"points": [[1, 1]], "dashed": True}])[0])
      and shape_faults(drawn=[{"points": []}])[1] != [])
check("a drawn line may end in an arrowhead", shape_faults(drawn=[{"points": [[0, 0], [1, 1]], "arrow": True}]) == ([], []))
# What the page prints outside the grid: a label a square, a caption a side.
NESW = {"top": {"labels": ["1", "2", "", "4"], "caption": "NORTH"}, "left": {"caption": "WEST"}}
check("edge labels, one a square, and captions pass", shape_faults(edgeLabels=NESW) == ([], []))
check("an edge with too few labels, or none that says anything, is flagged", all(
    "the right edge" in str(shape_faults(edgeLabels={"right": {"labels": labels}})[0]) for labels in (["1"], [""] * 4)))
check("bars to add stand where the preamble speaks of them", shape_faults(
    barsToAdd=True, preamble="Twenty-two bars have been omitted.") == ([], []) == shape_faults(barsToAdd=True, preamble="Solvers must add the bars."))
check("... and not where it does not, nor on a board", "speaks of no bars" in str(shape_faults(barsToAdd=True, preamble="Solve the bar bill.")[0])
      and pi.added_bars_faults({"barsToAdd": True, "preamble": "Add bars.", "board": {}}) == ["`barsToAdd` on a `board`"])
for said in ("Bars (which show 180-degree symmetry) and numbers need not be included in submissions.", "Bars and numbers are not required.",
             "The grid pattern, which has 180-degree symmetry, must be shown but cell numbers are optional.",
             "This must include all bars (which exhibit 180-degree symmetry) but only two clue numbers.",
             "After completing the grid, most bars must be rearranged within their rows.",
             "Solvers are not required to put in the remaining bars and numbers."):
    check(f"bars are the solver's: {said}", shape_faults(barsToAdd=True, preamble=said) == ([], []))
for said in ("Numbers need not be included in submissions.", "The bars are printed. Numbers are not required.", "The grid pattern has 180-degree symmetry.",
             "One letter must be shown in each cell.", "Solvers are not required to put in the remaining numbers."):
    check(f"no bars are the solver's: {said}", "speaks of no bars" in str(shape_faults(barsToAdd=True, preamble=said)[0]))
check("blank cells the solver may show are squares to black out", shape_faults(
    blocksToAdd=True, preamble="Solvers may present blank cells however they see fit.") == ([], []))
check("cells left blank by the page are not", "speaks of no squares" in str(shape_faults(blocksToAdd=True, preamble="Two blank cells hold a name.")[0]))
check("a page may call them heavy lines, to be marked or discovered", all(pi.ADDS_BARS.search(said) for said in (
    "The ends are to be marked by heavy lines.", "Bars must be marked.", "The bars are to be discovered.", "Solvers must use bars to partition it.",
    "It is necessary to put in the conventional numbers as well as the (180 degree) rotationally symmetrical bars.")))
check("blocks to add stand where the preamble speaks of squares to black out", all(
    shape_faults(blocksToAdd=True, preamble=said) == ([], []) for said in (
        "The stops are blacked-out squares.", "The blocked cells are symmetrical.", "Solvers must add the blocks.", "Unused cells may be blacked out.")))
check("... and not where it does not, nor on a board", "no squares to black out" in str(
    shape_faults(blocksToAdd=True, preamble="Black is to move.")[0]) and pi.added_blocks_faults(
    {"blocksToAdd": True, "preamble": "Add blocks.", "board": {}}) == ["`blocksToAdd` on a `board`"])
HALVES = {"left": {"captions": ["Section A", "Section B"]}}
check("a side may name its two halves, and nothing else then", shape_faults(edgeLabels=HALVES) == ([], []) and all(
    "equal parts" in str(shape_faults(edgeLabels={"left": bad})[0]) for bad in (
        {"captions": ["A", "B", "C"]}, {"captions": ["A", "B"], "caption": "WEST"})))


def clue_faults(preamble="Each pair is in code.", **keys):
    first = {"number": 1, "direction": "across", "clue": {"text": "One", **({"coded": keys.pop("coded")} if "coded" in keys else {})}, **keys}
    page = {"preamble": preamble, "entries": [first, {"number": 3, "direction": "across", "printedNumber": 2, "clue": {"text": "Two"}}]}
    return pi.coded_faults(page) + pi.misnumbered_faults(page)


check("letters in code before a clue pass where the preamble speaks of a code", clue_faults(coded="MN") == []
      and "no code" in str(clue_faults("Solve the clues.", coded="MN")))
check("a misprinted number is not the light's own, stands beside no label, and is one clue's", clue_faults() == []
      and "its own number" in str(clue_faults(printedNumber=1)) and "no label" in str(clue_faults(printedNumber=5, label="1B"))
      and "2 across clues" in str(clue_faults(printedNumber=2)))
check("a reference mark and the own number may stand beside a misprinted one, and no other label may",
      clue_faults(printedNumber=5, label="*1") == [] and "no label" in str(clue_faults(printedNumber=5, label="*5"))
      and "no label" in str(clue_faults(printedNumber=5, label="1")) and "no label" in str(clue_faults(printedNumber=5, label="*1A")))
check("a side the grid has not, and a side with nothing on it, are refused by the schema",
      all(shape_faults(edgeLabels=bad)[1] for bad in ({"north": {"caption": "N"}}, {"top": {}}, {})))
check("edge labels on a round grid are flagged",
      "board" in str(pi.edge_faults({**LISTED, "board": {"shape": "round"}, "edgeLabels": NESW})))
# A page that prints no entry numbers, and so names no square by one.
# LISTED without the numbers it prints, which `noNumbers` says a page has none of
UNNUMBERED = {k: v for k, v in LISTED.items() if k != "squareLabels"}
unnumbered = []
pi.check_extra_cells({**UNNUMBERED, "noNumbers": True}, unnumbered)
check("a grid may print no numbers", unnumbered == [] and shape_faults(noNumbers=True)[1] == [])
check("but not beside printed names", "`noNumbers`" in str(shape_faults(noNumbers=True, squareLabels=[[""] * 4] * 4)[0]))
# Listener 4246's rows, open at both edges, on a page with no numbers: the lights are counted by their first squares.
def open_edged(second):
    flags = []
    pi.check_paths({"id": "open-1", "noNumbers": True, "lightPaths": "line", "dimensions": {"cols": 4, "rows": 2},
                    "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4},
                                {"number": second, "direction": "across", "position": {"x": 3, "y": 1}, "length": 3,
                                 "cells": [{"x": 3, "y": 1}, {"x": 0, "y": 1}, {"x": 1, "y": 1}]}]}, flags)
    return [why for _, _, why in flags]


check("lights that run off an edge need no printed names where the page prints no number", open_edged(2) == [])
check("their numbers are counted", len(open_edged(5)) == 1 and "reading order" in open_edged(5)[0])
# A letter printed in a square of no light, which bars shut in on every side or not.
BOXED = {"id": "boxed-1", "dimensions": {"cols": 3, "rows": 3}, "marked": [{"x": 1, "y": 1, "text": "A"}],
         "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"text": "A"}}]}
def boxed_faults(bars, **keys):
    flags = []
    pi.check_extra_cells({**BOXED, "bars": bars, **keys}, flags)
    return flags


check("a mark in a square boxed in on all four sides passes", boxed_faults([".b.", "r+.", "..."]) == [])
check("one open on any side, or a box marked without a text, is flagged",
      all(boxed_faults(bars) for bars in (["...", "r+.", "..."], [".b.", ".+.", "..."], [".b.", "rb.", "..."], [".b.", "rr.", "..."]))
      and boxed_faults([".b.", "r+.", "..."], marked=[{"x": 1, "y": 1, "shaded": True}]))
# What a clue prints after its number, on a grid of plain lights.
def labelled(label):
    puzzle = {**BOXED, "marked": [], "entries": [dict(BOXED["entries"][0])]}
    puzzle["entries"][0]["label"] = label
    return paths(puzzle)


check("a label of the clue's number and what is printed about it passes",
      all(labelled(label) == [] for label in ("1B", "1B, 7D", "B1", "1-7", "1 back", "1 (R)", "**1", "(**1U)")))
check("another number, or the number alone, is flagged",
      all("label without lightPaths" in str(labelled(label)) for label in ("2B", "12B", "1", "7-1", "B2")))
MAP = {"top": {"labels": ["A", "B", "C"]}, "left": {"labels": ["1", "2", "3"]}}


def referred(label, **keys):
    return paths({**BOXED, "marked": [], "entries": [{**BOXED["entries"][0], "label": label}], **keys})


check("on a grid named along its edges a label may name the light's first square, either name first",
      all(referred(label, edgeLabels=MAP) == [] for label in ("A1", "1A", "A1-C1")))
check("but no other square, and none without the edges' names", all("label without lightPaths" in str(why) for why in (
    referred("B2", edgeLabels=MAP), referred("D4", edgeLabels=MAP), referred("A2"))))
ROWED = {"dimensions": {"cols": 3, "rows": 2}, "edgeLabels": {"top": {"labels": ["1", "2", "3"]}, "left": {"labels": ["1", "2"]}}}


def rowed(label, direction="across", x=0, y=1, length=3):
    return pi.own_label(ROWED, {"number": 4, "direction": direction, "position": {"x": x, "y": y}, "length": length,
                                "label": label})


check("a label may be the edge's name of the whole row or column its light fills",
      rowed("2") and rowed("3", "down", 2, 0, 2))
check("but not of another, of the lines across it, or of a light that fills only part",
      not any((rowed("1"), rowed("2", length=2), rowed("1", "down", 2, 0, 2), rowed("3"))))
check("a light labelled as entered backwards is turned round, its number where it was", (lambda p: (
    file_typed_pages.label_clues(p, {"1-across": "1B"}), p["lightPaths"], p["entries"][0]["position"],
    p["squareLabels"][0]))({**BOXED, "marked": [], "entries": [dict(BOXED["entries"][0])]})
      == (None, "line", {"x": 2, "y": 0}, ["1", "", ""]))
check("a label for no light holds the page", "9-down" in file_typed_pages.label_clues(BOXED, {"9-down": "9U"}))


def run_on(pointer, count="5"):
    """The group a label "1-2" gives its light, over a light whose clue is `pointer`."""
    entries = {f"{n}-down": {"number": n, "direction": "down", "length": size, "clue": {"text": text, "enumeration": count}}
               for n, size, text in ((1, 3, "One clue"), (2, 2, pointer))}
    file_typed_pages.link_label(entries, "1-down", "1-2")
    return entries["1-down"].get("group")


check("a label that runs on through a light which points back links the two", run_on("See 1 and 3") == ["1-down", "2-down"])
check("but not one with a clue of its own, one that points elsewhere, or a count of other lights",
      not (run_on("A clue") or run_on("See 11") or run_on("See 1", "6")))


def worded(label, pointer="See 6.", count=None):
    """The group a label gives 6 across on a page of no counts, or of one where `count` is given."""
    entries = {f"{n}-across": {"number": n, "direction": "across", "length": 5, "clue": {"text": text, **({"enumeration": count} if count else {})}}
               for n, text in ((6, "A rival"), (35, pointer))}
    file_typed_pages.link_label(entries, "6-across", label)
    return entries["6-across"].get("group")


check("two lights with a word printed between them are linked on a page of no counts (Listener 333)",
      worded("6 the 35") == worded("(6 the 35)") == ["6-across", "35-across"])
check("but not where the other light has a clue or points elsewhere, on a page of counts, or under a note on the letters",
      not (worded("6 the 35", "A clue") or worded("6 the 35", "See 16") or worded("6 the 35", count="3,3,5")
           or worded("6 rev 35") or worded("6 and 35", count="3,3,5") or worded("35 the 6")))
check("lights joined by \"and\" are linked on such a page by the label and pointer alone", worded("6 and 35") == ["6-across", "35-across"])
sloped = {"entries": [{"number": 1, "direction": "across", "clue": {"text": "As it is", "enumeration": "4"}},
                      {"number": 2, "direction": "down", "clue": {"lines": []}}]}
check("a clue in italics is marked over its whole text", file_typed_pages.slope_clues(sloped, ["1-across"]) is None
      and sloped["entries"][0]["clue"]["italics"] == [{"at": 0, "length": 8}])
check("one typed for a light with no clue holds the page",
      all(file_typed_pages.slope_clues(sloped, [light]).startswith("held") for light in ("2-down", "9-down")))
clued = {"entries": [{"number": 1, "direction": "across"}]}
check("a further clue goes on its light, and one for no light holds the page",
      file_typed_pages.add_clues(clued, {"1-across": [{"text": "Fish"}]}) is None
      and clued["entries"][0]["alsoClued"] == [{"text": "Fish"}]
      and "9-down" in file_typed_pages.add_clues(clued, {"9-down": [{"text": "Fish"}]}))
two = [["o.", ".."]] * 2
check("two agreeing readings give the shape, one or two that differ hold the page",
      file_typed_pages.shape_values({"blank": two}) == ({"blank": ["o.", ".."]}, None)
      and all(file_typed_pages.shape_values({"blank": r})[1].startswith("held") for r in (two[:1], [two[0], [".o", ".."]])))
check("every typed shape has two agreeing readings", all(
    file_typed_pages.shape_values(seen)[0] is not None for seen in file_typed_pages.seen_shapes().values()))

heads = ["ZONE ONE, Across then Down."] * 2
check("agreeing typed headings end the preamble, once", all(
    file_typed_pages.headed_preamble(p, heads) == ("Three zones. ZONE ONE, Across then Down.", None)
    for p in ("Three zones.", "Three zones. ZONE ONE, Across then Down.")))
check("one reading of the headings, two that differ, or no preamble hold the page", all(
    file_typed_pages.headed_preamble(p, h)[0] is None and file_typed_pages.headed_preamble(p, h)[1].startswith("held")
    for p, h in (("Three zones.", heads[:1]), ("Three zones.", [heads[0], "ZONE TWO."]), (None, heads))))
check("every typed heading has two agreeing readings", all(
    len(h) == 2 and h[0] == h[1] for h in file_typed_pages.seen_headings().values()))


# Forms whose numbers are not the whole grid's: parts with numbers of their own, unnumbered clues, one-square lights.
def numbering(puzzle):
    flags = []
    pi.check_numbering(puzzle, flags)
    return [why for _, _, why in flags]


class Fgl:
    """The fields of file_gale_listener.build these forms change."""
    @staticmethod
    def build(reading, rows):
        cells = reconstruct_grid.light_cells(rows)
        return {"id": reading.get("id", "listener-1"), "bars": rows, "dimensions": {"cols": len(rows[0]), "rows": len(rows)},
                "entries": [{"number": n, "direction": d, "position": {"x": c[0][1], "y": c[0][0]}, "length": len(c),
                             "clue": {"missing": True} if (c_ := reading["clues"].get(f"{n}-{d}") or {}).get("noCluePrinted") or not c_ else c_,
                             "solution": None}
                            for (n, d), c in sorted(cells.items(), key=lambda kv: (kv[0][1], kv[0][0]))]}


def clued(said):
    return {"clues": {k: {"text": t, "enumeration": str(n)} for k, (t, n) in said.items()}}


def spoilt(puzzle, change):
    wrong = copy.deepcopy(puzzle)
    change(wrong)
    return paths(wrong) + numbering(wrong)


SPLIT = ["....", ".r..", ".r.."]
SIDES = {(0, 0): 1, (0, 1): 2, (1, 0): 3, (2, 0): 4, (0, 2): 1, (0, 3): 2, (1, 2): 3, (2, 2): 4}
PAIRS = {"1-across": ("one", 4), "3-across": ("a : b", 2), "4-across": ("c : d", 2), "1-down": ("e : f", 3), "2-down": ("See preamble", 3)}
TOLD = "Each clue, apart from 1 across, consists of two clues, either side of the central bar. Deduce the clues to 2 down."
parted, own, why = file_typed_pages.parted_puzzle(Fgl, clued(PAIRS), SPLIT, SIDES, TOLD)
check("a grid of two numbered halves is filed in sequence, each light labelled by its half", parted and not why
      and [e["label"] for e in parted["entries"]] == ["1A", "3A left", "3A right", "4A left", "4A right",
                                                      "1D left", "2D left", "1D right", "2D right"]
      and [e["number"] for e in parted["entries"]] == [1, 5, 6, 7, 8, 1, 2, 3, 4]
      and [line["clue"]["text"] for line in parted["offGrid"]] == list("abcdef")
      and own == {"1-across": "1-across", "2-down": "2-down", "4-down": "2-down"}
      and paths(parted) == [] and numbering(parted) == [], str((why, parted and (paths(parted), numbering(parted)))))
check("halves whose clues are not two each, or whose lights differ, are refused", all(
    file_typed_pages.parted_puzzle(Fgl, clued({**PAIRS, **wrong}), SPLIT, SIDES, told)[2] for wrong, told in (
        ({"3-across": ("a", 2)}, TOLD), ({"2-down": ("a : b", 3)}, TOLD), ({"3-across": ("a : b", 3)}, TOLD),
        ({}, TOLD.replace("1 across", "3 across")), ({}, TOLD.replace("2 down", "1 down")))))
check("a wrong label, part or printed number is refused", all(spoilt(parted, change) for change in (
    lambda p: p["entries"][1].update(label="3A right"), lambda p: p["numberedParts"][1].update(x=1),
    lambda p: p["numberedParts"][1].update(name="left"), lambda p: p["squareLabels"][1].__setitem__(2, "5"),
    lambda p: p["squareLabels"][1].__setitem__(1, "9"), lambda p: p.pop("numberedParts"), lambda p: p["entries"][2].pop("label"),
    lambda p: p["entries"][2].update(number=9))))

OPEN, FEW = ["...", "...", "..."], {(0, 0): 1, (1, 0): 2}
NUMBERED = {"1-across": ("a", 3), "1-down": ("b", 3), "2-across": ("c", 3)}
FREE, COUNTED = [{"clue": {"text": t, "enumeration": "3"}} for t in "def"], "Each of 3 unnumbered clues has a letter too many."
bare, _, why = file_typed_pages.unnumbered_puzzle(Fgl, clued(NUMBERED), OPEN, FREE, FEW, COUNTED)
check("lights with no number take the numbers after the last printed one", bare and not why
      and [(e["number"], e["direction"], e.get("unnumbered", False)) for e in bare["entries"]] == [
          (1, "across", False), (2, "across", False), (3, "across", True), (1, "down", False), (4, "down", True), (5, "down", True)]
      and paths(bare) == [] and numbering(bare) == [], str((why, bare and (paths(bare), numbering(bare)))))
WORDED = [*FREE[:2], {"clue": {"text": "g (3, two words)"}}]
check("a count in words is read off its line", file_typed_pages.unnumbered_puzzle(Fgl, clued(NUMBERED), OPEN, WORDED, FEW, COUNTED)[0])
check("another count of lines, in the preamble or the list, or other lengths, is refused", all(
    file_typed_pages.unnumbered_puzzle(Fgl, clued(NUMBERED), OPEN, lines, FEW, told)[2] for lines, told in (
        (FREE, COUNTED.replace("3", "4")), (FREE[:2], COUNTED), (FREE[:2], COUNTED.replace("3", "2")),
        ([*FREE[:2], {"clue": {"text": "g", "enumeration": "4"}}], COUNTED),
        ([*FREE[:2], {"clue": {"text": "g (4, two words)"}}], COUNTED))))
check("an unnumbered light out of its place, without its flag, or on another page is refused", all(spoilt(bare, change) for change in (
    lambda p: p["entries"][4].update(number=5) or p["entries"][5].update(number=4), lambda p: p["entries"][2].pop("unnumbered"),
    lambda p: p["entries"][0].update(unnumbered=True), lambda p: p["offGrid"].pop(), lambda p: p.pop("looseClues"),
    lambda p: p.update(preamble="Each of 2 unnumbered clues"))))

# Loose answers that go where they fit, among lights with and without a number, some of them unclued.
SOME = {k: NUMBERED[k] for k in ("1-across", "2-across")}
TITLED = [{"heading": "DEFINITION-ONLY", "clue": {"text": "d"}}, {"clue": {"text": "e"}}, {"clue": {"text": "f"}}]
FIT = "Answers to three definition-only clues go where they fit. One further grid entry is unclued."
some, _, why = file_typed_pages.unnumbered_puzzle(Fgl, clued(SOME), OPEN, TITLED, FEW, FIT)
check("a loose answer's light, or an unclued one, is unnumbered though a clued light crosses it at a number", some and not why
      and [(e["number"], e["direction"], e.get("unnumbered", False)) for e in some["entries"]] == [
          (1, "across", False), (2, "across", False), (3, "across", True), (4, "down", True), (5, "down", True), (6, "down", True)]
      and [e["clue"] for e in some["entries"] if "lines" in e["clue"]] == [{"lines": []}] * 4
      and paths(some) == [] and numbering(some) == [], str((why, some and (paths(some), numbering(some)))))
SPLITS = "Each clue leads to a word that can be split up into two three-letter words, to be entered where they fit."
check("a clue line may give several answers of one length, as the preamble says",
      file_typed_pages.unnumbered_puzzle(Fgl, clued(SOME), OPEN, TITLED[:2], FEW, SPLITS)[0])
check("loose lines, unclued lights and lights with no clue that do not add up are refused", all(
    file_typed_pages.unnumbered_puzzle(Fgl, clued(clues), OPEN, lines, numbers, told)[2] for clues, lines, numbers, told in (
        (SOME, TITLED, FEW, FIT.replace("One further", "Two further")), (SOME, TITLED, FEW, FIT.replace("three", "four")),
        (SOME, TITLED, FEW, FIT.replace("One further grid entry is", "Some are")), (SOME, TITLED[:2], FEW, FIT),
        (SOME, TITLED, FEW, FIT.split(".")[0]), (NUMBERED, TITLED, FEW, FIT), (SOME, TITLED, FEW, SPLITS),
        (SOME, TITLED[:2], FEW, SPLITS.replace("three-letter", "four-letter")),
        (SOME, [*TITLED[:2], {"clue": {"text": "f", "enumeration": "3"}}], FEW, FIT),
        (SOME, TITLED, {(0, 0): 1, (1, 0): 3}, FIT), (SOME, TITLED, {(0, 0): 1, (1, 1): 2}, FIT))))
check("the write gate holds the same sum", all(spoilt(some, change) for change in (
    lambda p: p["offGrid"].pop(), lambda p: p.update(preamble=FIT.replace("One", "Two")),
    lambda p: p["entries"][3].update(number=1), lambda p: p["entries"][2].pop("unnumbered"))))
TYPED = {"preamble": FIT}


class BarFgl(Fgl):
    unlit, stray_bar, order = staticmethod(lambda rows: []), staticmethod(lambda rows: None), staticmethod(str)
    boxed_seen = staticmethod(lambda pid: frozenset())


def formed(ours=((0, 0, 1), (1, 0, 2)), numbers=(FEW, FEW), notes=(TYPED, TYPED)):
    return file_typed_pages.printed_form(
        BarFgl, "listener-1", clued(SOME), TITLED, {"a": OPEN, "b": OPEN}, list(numbers), dict(enumerate(notes)), FIT,
        [{"grid": {"rows": OPEN}, "fit": {"printed": [list(p) for p in ours]}}])


check("a page with loose answers in unnumbered lights is filed where the scan's own numbers are the typed ones",
      formed()[0] and not formed()[2], str(formed()[2]))
check("a scan with no number or another, or two readers apart, hold it", all(formed(**wrong)[2].startswith("held: ") for wrong in (
    {"ours": ()}, {"ours": ((0, 0, 1), (1, 0, 3))}, {"numbers": (FEW, {(0, 0): 1})}, {"notes": (TYPED,)},
    {"notes": (TYPED, {"preamble": FIT.replace("One", "Two")})})))

# Our reader takes a box printed against the grid's edge for a line of squares of it (Listener 3885).
BARS, SPOTS = [".r.", "b..", "..."], [[0, 0, 1], [0, 2, 2], [1, 1, 3]]
STARTS = {(y, x): n for y, x, n in SPOTS}


def against(grid, printed=SPOTS, at=STARTS):
    return file_typed_pages.unlike_ours([{"grid": {"rows": grid}, "fit": {"printed": printed}}], BARS, at)


check("an empty strip barred off at any edge of our reader's grid is no part of it", all(against(*boxed) == (SPOTS, None) for boxed in (
    ([*BARS[:2], "bbb", "..."],), (["bbb", *BARS], [[y + 1, x, n] for y, x, n in SPOTS]),
    ([".rr.", "b.r.", "..r."],), (["r.r.", "rb..", "r..."], [[y, x + 1, n] for y, x, n in SPOTS]))))
# An annex typed to the right: our reader's wider grid holds it beside the numbered one (Listener 2283).
WIDE = [line + ".." for line in BARS]


def beside(printed):
    return file_typed_pages.unlike_ours([{"grid": {"rows": WIDE}, "fit": {"printed": printed}}], BARS, STARTS, beside_right=True)


check("with a grid typed on the right, our reader's left columns are the numbered grid, every number still tried",
      against(WIDE)[1] and beside(SPOTS) == (SPOTS, None) and all(beside([*SPOTS, odd])[1] for odd in ([2, 1, 4], [0, 4, 4])))
check("a strip's dark squares need no bar above them, and only those", all(
    against(grid) == (SPOTS, None) for grid in ([*BARS[:2], "bb.", "..#"], [*BARS[:2], "b..", ".##"]))
      and all(against(wrong)[1] for wrong in ([*BARS[:2], "bb.", "#.."], [*BARS[:2], "b..", "..#"], [*BARS[:2], "...", "###"])))
check("a number that differs above the strip still holds the page",
      "does not number the cells" in (against([*BARS[:2], "bbb", "..."], [*SPOTS[:2], [1, 1, 4]])[1] or ""))
check("another size, or a strip with a bar, a number or another grid beside it, is refused with both sizes", all(
    "is 4x3 and the typed one 3x3" in (against(*wrong)[1] or "") for wrong in (
        ([*BARS, "..."],), ([*BARS[:2], "bb.", "..."],), ([*BARS[:2], "bbb", ".r."],),
        ([*BARS[:2], "bbb", "..."], [*SPOTS, [3, 0, 4]]), ([".r.", "...", "bbb", "..."],))))

# A preamble that counts no unclued lights, on a page whose printed solution shows them all (Listener 3732).
ALONE, BLANK = {"1-across": ("a", 3), "3-across": ("c", 3)}, {(0, 0): 1, (1, 0): 2, (2, 0): 3}
SHOWN = {"true": "3 unclued lights", "solution": "listener-2", "quote": "The filled grid.",
         "lights": {"1.0.across": "DEF", "0.0.down": "ADG", "0.1.down": "BEH"}, "loose": {"0.2.down": "CFI"}}


def shown_by(proof=SHOWN, seen=None, told="Answers go where they fit."):
    return file_typed_pages.unnumbered_puzzle(Fgl, clued(ALONE), OPEN, FREE[:1], BLANK, told, proof,
                                              {"2-across": (1, 3)} if seen is None else seen)


shown, _, why = shown_by()
paper_notes.MISCOUNTS[shown["id"]] = SHOWN  # the write gate looks the row up by the puzzle's id
check("unclued lights the printed solution shows are filed, a numbered one under its number", shown and not why
      and [(e["number"], e["direction"], e.get("unnumbered", False), e["clue"].get("missing", False)) for e in shown["entries"]] == [
          (1, "across", False, False), (2, "across", False, True), (3, "across", False, False),
          (4, "down", True, False), (5, "down", True, False), (6, "down", True, False)]
      and shown["preamble"] == "Answers go where they fit."
      and paths(shown) == [] and numbering(shown) == [], str((why, shown and (paths(shown), numbering(shown)))))
check("a solution that does not show them, or a number nobody looked for, holds it", all(shown_by(**wrong)[2] for wrong in (
    {"proof": None}, {"seen": {}}, {"seen": {"2-across": (1, None)}}, {"proof": {**SHOWN, "true": "2 unclued lights"}},
    {"proof": {**SHOWN, "loose": {}}}, {"proof": {**SHOWN, "loose": {"0.2.down": "CFX"}, "lights": {**SHOWN["lights"], "1.0.across": "DEY"}}},
    {"proof": {**SHOWN, "lights": {"0.2.down": "CFI", "0.0.down": "ADG", "0.1.down": "BEH"}, "loose": {"1.0.across": "DEF"}}},
    {"told": "The one unclued light is thematic."})))
unwritten = {"4-down", "5-down", "6-down"}
check("only a light the page's rows name is whole with no clue, never a clue lost",
      (file_typed_pages.clueless(shown, {"2-across": (1, 3)}), file_typed_pages.clueless(shown, {})) == ({*unwritten, "2-across"}, unwritten)
      and file_typed_pages.clueless({"entries": [{**e, "clue": {"text": "", "missing": True}} if e["number"] == 2 else e
                                                 for e in shown["entries"]]}, {"2-across": (1, 3)}) == unwritten)
check("the write gate counts a number printed with no clue", spoilt(shown, lambda p: p.update(preamble="2 unclued lights.")))
del paper_notes.MISCOUNTS[shown["id"]]
check("and wants the row that proves it", paths(shown))

NOTE = ("[listener-1271] The apparent mistakes in some of the clues, viz. 10A, pgtal (pigtail), 3D, agrmnt (agreement), etc., "
        "and the discrepancies between the number of letters in the answers to the clues and the corresponding number of "
        "squares in the diagram indicated the theme of the puzzle and its title of Deduplication.")
SHUT, AT = ["r..", "..."], {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4}
LOST = {"1-across": ("a", 3), "1-down": ("b", 2), "2-across": ("c", 2), "2-down": ("d", 2), "3-down": ("e", 2), "4-across": ("f", 5)}


def lone_of(clues, pid="listener-1269", note=NOTE):
    return file_typed_pages.one_square_puzzle(Fgl, {**clued(clues), "id": pid}, SHUT, AT, pid, note)


lone, why = lone_of(LOST)
check("a light of one square is filed where the solution's words say letters are left out", lone and not why
      and [e["length"] for e in lone["entries"]] == [1, 2, 3, 2, 2, 2] and paths(lone) == [] and numbering(lone) == [],
      str((why, lone and (paths(lone), numbering(lone)))))
check("a clue with no light, a light with no clue, a count under its light or an unquoted note is refused", all(
    lone_of(*args)[1] for args in (
        ({**LOST, "3-across": ("g", 4)},), ({k: v for k, v in LOST.items() if k != "4-across"},),
        ({**LOST, "4-across": ("f", 2)},), (LOST, "listener-1270"),
        (LOST, "listener-1269", "[listener-1271] The answers lose letters."), (LOST, "listener-1269", NOTE.split("] ")[1]))))
check("a one-square light that is part of a run, or a note from another page, is refused", all(spoilt(lone, change) for change in (
    lambda p: p.pop("oneSquareLights"), lambda p: p["entries"][2].update(length=1), lambda p: p.pop("squareLabels"),
    lambda p: p["solutionNote"].update(page="listener-1268"), lambda p: p.update(preamble=NOTE),
    lambda p: p["entries"].pop(1))))
check("a note stands beside a preamble that does not say it", not spoilt(lone, lambda p: p.update(preamble="Words.")))

# A page whose counts are its lights', one square long or not, wants no note, and a marker's number its preamble's words.
EXACT = {"1-across": ("a", 1), "1-down": ("b", 2), "2-across": ("c", 2), "2-down": ("d", 2), "3-down": ("e", 2), "4-across": ("f", 3)}
lone, why = lone_of(EXACT, "listener-7", None)
check("a light of one square with the count (1) is filed with no note", lone and not why and lone["oneSquareLights"] is True
      and "solutionNote" not in lone and paths(lone) == [] and numbering(lone) == [], str((why, lone and (paths(lone), numbering(lone)))))
check("and a count off its light holds it", lone_of(LOST, "listener-7", None)[1])


def linked_of(count, others=(), **group):
    """EXACT with 1 across (one square) the tail of 2 across, whose count is `count`."""
    laid = {**clued({**EXACT, "1-across": ("See 2.", ""), "2-across": ("c", count)}), "id": "listener-7"}
    laid["clues"]["2-across"]["group"] = group.get("group") or ["2-across", "1-across"]
    return file_typed_pages.one_square_puzzle(Fgl, laid, SHUT, AT, "listener-7", others=others)


lone, why = linked_of(3)
check("a linked clue counts all its lights, one of them one square long", lone and not why and paths(lone) == []
      and [e.get("group") for e in lone["entries"]][:2] == [None, ["2-across", "1-across"]], str((why, lone and paths(lone))))
check("and is held by a count of its own light alone, unless the clue counts other words",
      linked_of(2)[1] and not linked_of("7,6", {"2-across"})[1])
check("a link to a light with no line of its own holds the page", "no line" in str(linked_of(3, group=["2-across", "9-across"])[1]))


def twice_of(first="4", second="5", own=None, label="(4-1D) f", typed_lines=True):
    """EXACT with 1 down the last light of both 2 across and 4 across, and no line of its own but `own`."""
    lines = {"1-across": ("a", "1"), "2-across": ("(2-1D) c", first), "2-down": ("d", "2"), "3-down": ("e", "2"), "4-across": (label, second)}
    lines.update({"1-down": own} if own else {})
    laid = {**clued(lines), "id": "listener-7"}
    for head in ("2-across", "4-across"):
        laid["clues"][head]["group"] = [head, "1-down"]
    return file_typed_pages.one_square_puzzle(Fgl, laid, SHUT, AT, "listener-7", lines=lines if typed_lines else None)


lone, why = twice_of()
check("two linked clues may end in one light that has no line, where both labels name it and both counts fit",
      lone and not why and [e["clue"] for e in lone["entries"] if (e["number"], e["direction"]) == (1, "down")] == [{"missing": True}], str(why))
check("but not with a count that does not fit, a label that does not name it, a line that names one clue or is a clue, or unread labels",
      all(twice_of(**bad)[1] for bad in ({"second": "6"}, {"first": "2"}, {"label": "f"}, {"own": ("See 2.", None)},
                                         {"own": ("A clue", "2")}, {"typed_lines": False})))
MARKED_AT = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (1, 1): 5}
MARKED_CLUES = {"1-across": ("a", 3), "1-down": ("b", 2), "2-down": ("d", 2), "3-down": ("e", 2), "4-across": ("f", 3)}


def marked_of(preamble):
    return file_typed_pages.one_square_puzzle(Fgl, {**clued(MARKED_CLUES), "id": "listener-7", "preamble": preamble},
                                              ["...", "..."], MARKED_AT, "listener-7")


shown_at, why = marked_of("The diagonal 1-5 spells a name.")
check("a number the preamble names on a diagonal stands in a square with no clue", shown_at and not why
      and "oneSquareLights" not in shown_at and shown_at["squareLabels"], str(why))
check("and one it does not name holds the page", "[5]" in str(marked_of("Every answer is a name.")[1]))

ruled = pi.counts_altered
pi.counts_altered = lambda pid, said: {"across": {-2}, "down": {-2}} if "ABC DEF" in (said or "") else None
solved = {"id": "listener-7", "dimensions": {"rows": 2, "cols": 3}, "solutionNote": {"page": "listener-9", "text": "ABC DEF"},
          "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3},
                      {"number": 4, "direction": "across", "position": {"x": 0, "y": 1}, "length": 3}]}
noted = lambda change: pi.note_faults((lambda p: (change(p), p)[1])(copy.deepcopy(solved)))
check("a solved grid is a note where it has the puzzle's shape and its answers", noted(lambda p: None) == []
      and noted(lambda p: p["entries"][0].update(solution="ABC")) == [])
check("and is refused with another shape or another answer", all(map(noted, (
    lambda p: p["dimensions"].update(rows=3), lambda p: p["entries"][0].update(solution="ABD")))))
pi.counts_altered = ruled

# Headings that list their clues are `clueGroups`, every light in one group.
LIGHTS = ["1-across", "4-across", "5-across", "1-down", "2-down"]
GROUPS = [{"heading": "THEMATIC ACROSS", "lights": ["4-across"]}, {"heading": "ACROSS", "lights": ["1-across", "5-across"]},
          {"heading": "DOWN", "lights": ["1-down", "2-down"]}]
headed = file_typed_pages.headed_groups
check("headings over listed clues are groups, a heading's ACROSS or DOWN saying which light a number means",
      headed("THEMATIC ACROSS: 4; ACROSS: 1, 5; DOWN: 1, 2.", LIGHTS) == (GROUPS, None))
check("a letter says which light a number means",
      headed("TURN 1: 1d, 5, 2; TURN 2: 4, 1a.", LIGHTS)[0][0]["lights"] == ["1-down", "5-across", "2-down"])
check("headings with no clue numbers are none", headed(heads[0], LIGHTS) == (None, None))
check("a number of two lights with nothing to say which, one of no light, and a list half typed hold the page", all(
    headed(text, LIGHTS)[0] is None and headed(text, LIGHTS)[1].startswith("held")
    for text in ("TURN 1: 1, 5, 2; TURN 2: 4, 1a.", "TURN 1: 1d, 5, 2; TURN 2: 9, 1a.", "TURN 1: 1d, 5, 2; TURN 2 4, 1a.")))


def group_faults(printed):
    """(the SHAPE faults, the schema's faults) of a puzzle of LIGHTS with `clueGroups` as `printed`."""
    flags, puzzle = [], {"id": "headed-1", "clueGroups": printed, "entries": [
        {"number": int(i.split("-")[0]), "direction": i.split("-")[1]} for i in LIGHTS]}
    pi.check_clue_groups(puzzle, flags)
    return ([why for *_, why in flags],
            [why for why in puzzle_schema.validate(puzzle_schema.order(puzzle)) if "clueGroups" in why])


check("groups of every light pass", group_faults(GROUPS) == ([], []))
check("a light in no group is flagged", "2-down is in no group" in str(group_faults(
    [*GROUPS[:2], {"heading": "DOWN", "lights": ["1-down"]}])[0]))
check("a light in two groups is flagged", "4-across is listed 2 times" in str(group_faults(
    [*GROUPS[:2], {"heading": "DOWN", "lights": ["1-down", "2-down", "4-across"]}])[0]))
check("a group's light the puzzle lacks is flagged", "9-down is no light" in str(group_faults(
    [*GROUPS, {"heading": "MORE", "lights": ["9-down"]}])[0]))
check("a group with no heading is refused after another",
      "group 3 has no heading" in str(group_faults([*GROUPS[:2], {"lights": ["1-down", "2-down"]}])[0]))
APART = {"gap": True, "lights": ["1-down", "2-down"]}
check("but for one that a space sets apart", group_faults([*GROUPS[:2], APART]) == ([], []))
WIDE = {"heading": "Anag. 21", "across": True}
check("a space sets no first group apart, nor one with a heading or after a label over both columns", all(
    "set apart by a `gap`" in str(group_faults(printed)[0]) for printed in (
        [APART, *GROUPS[:2]], [*GROUPS[:2], {**APART, "heading": "DOWN"}], [WIDE, APART, *GROUPS[:2]])))
check("a label across both columns heads no clue or some, above the others or below", all(
    group_faults(printed) == ([], []) for printed in (
        [*GROUPS, WIDE], [WIDE, *GROUPS], [*GROUPS[:2], {"heading": "DOWN", "lights": ["1-down"]}, {**WIDE, "lights": ["2-down"]}])))
check("one between them, two, or one of no words are flagged, and so is another heading over nothing", all(
    group_faults(printed)[0] for printed in ([GROUPS[0], WIDE, *GROUPS[1:]], [WIDE, *GROUPS, WIDE], [*GROUPS, {"across": True}],
                                             [*GROUPS, {"heading": "MORE"}])))
check("clues before any heading, or on a page with none, are a first group without one", all(
    group_faults(printed) == ([], []) for printed in (
        [{"lights": GROUPS[0]["lights"]}, *GROUPS[1:]], [{"lights": ["2-down", *LIGHTS[:4]]}])))

sys.exit(1 if fails else 0)
