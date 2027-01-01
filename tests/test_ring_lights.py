#!/usr/bin/env python3
# Lights that go round their numbers from a square nobody printed (`startHidden`): the path check takes them, refuses a
# wrong copy, and ring_lights.turn() finds each start from the whole fill.
#
#     python3 tests/test_ring_lights.py
import copy
import os
import sys

from _check import detailed_below as check, fails

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import apply_solution
import puzzle_integrity as pi
import reopen_answers
import ring_lights


def light(number, x, y):
    cells = [{"x": u, "y": v} for u, v in ring_lights.ring(x, y)]
    return {"number": number, "direction": "across", "position": dict(cells[0]), "length": 8, "cells": cells,
            "clue": {"text": "A clue"}, "solution": None}


# 2 is to the right of 1 and 3 below it; each shares three squares with it.
RINGS = {"id": "azed-1", "dimensions": {"cols": 5, "rows": 5}, "lightPaths": "line", "startHidden": True,
         "squareLabels": [[""] * 5, ["", "1", "", "2", ""], [""] * 5, ["", "3", "", "", ""], [""] * 5],
         "entries": [light(1, 1, 1), light(2, 3, 1), light(3, 1, 3)]}
FILL = {"1-across": "FGHABCDE", "2-across": "EDCPQRST", "3-across": "GFEUVWXY"}


def faults(puzzle):
    flags = []
    pi.check_paths(puzzle, flags)
    return [str(f) for f in flags]


def refuses(name, says, change):
    puzzle = copy.deepcopy(RINGS)
    change(puzzle)
    found = faults(puzzle)
    check(f"refused: {name}", any(says in f for f in found), found)


def later_start(puzzle):
    e = puzzle["entries"][0]
    e["cells"] = e["cells"][3:] + e["cells"][:3]
    e["position"] = dict(e["cells"][0])


def out_of_turn(puzzle):
    e = puzzle["entries"][1]
    e["cells"][1], e["cells"][2] = e["cells"][2], e["cells"][1]
    e["solution"] = "ABCDEFGH"


check("unsolved rings pass", faults(RINGS) == [], faults(RINGS))
refuses("solved rings from another square, with no flag", "is not printed at its first square",
        lambda p: p.pop("startHidden"))
refuses("the flag with no line paths", "startHidden goes with", lambda p: p.pop("lightPaths"))
refuses("an unsolved light that says where it starts", "clockwise from the top left", later_start)
refuses("a ring round another number", "do not go once round", lambda p: p["entries"][0].update(number=2))
refuses("squares out of turn", "do not go once round", out_of_turn)

puzzle = copy.deepcopy(RINGS)
check("the fill turns each light one way", ring_lights.turn(puzzle, FILL) == [])
for e in puzzle["entries"]:
    e["solution"] = FILL[f"{e['number']}-across"]
first = [(e["position"]["x"], e["position"]["y"]) for e in puzzle["entries"]]
check("each starts where its answer does", first == [(1, 2), (2, 2), (0, 2)], first)
check("solved rings pass", faults(puzzle) == [], faults(puzzle))

puzzle = copy.deepcopy(RINGS)
for name, change, says in (("a fill that crosses nowhere", {"2-across": "UVWXYZUV"}, "no way of turning"),
                           # 2's other five letters go round either way: two grids
                           ("a fill that fits many ways", {**dict.fromkeys(FILL, "AAAAAAAA"), "2-across": "AAAPQRST"},
                            "more ways than one"),
                           ("part of a fill", {"2-across": ""}, "2-across: no answer")):
    why = ring_lights.turn(puzzle, {**FILL, **change})
    check(f"refused: {name}", any(says in w for w in why) and puzzle == RINGS, why)

# Each rule an object says: the squares of a light, and the orders its answer may be read in.
SQUARES = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1), (1, 1)]
for name, rule, count in (("a cross read clockwise", {"squares": "compass", "way": "clockwise"}, 4),
                          ("a cross read either way", {"squares": "compass"}, 8),
                          ("a ring from its centre", {"centre": "first"}, 16),
                          ("a ring with its centre anywhere", {"centre": "any"}, 144),
                          ("a block walked by steps", {"centre": "any", "way": "steps"}, 40)):
    found = ring_lights.ways(ring_lights.ring(1, 1, rule), rule)
    check(f"{name}: {count} ways", len(found) == count and len(set(map(tuple, found))) == count, len(found))
check("the centre goes last unsolved", ring_lights.ring(1, 1, {"centre": "first"}) == SQUARES)
check("squares sort clockwise from any order", ring_lights.clockwise(sorted(SQUARES)) == SQUARES)

LIKE = {"id": "listener-1", "dimensions": {"cols": 2, "rows": 2}, "lightPaths": "line",
        "startHidden": {"squares": "printed", "way": "clockwise"}, "squareLabels": [["1", "1"], ["1", "1"]],
        "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4, "solution": None,
                     "cells": [{"x": x, "y": y} for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))], "clue": {"text": "A clue"}}]}
check("a light in the squares of its number passes", faults(LIKE) == [], faults(LIKE))
wrong = copy.deepcopy(LIKE)
wrong["entries"][0].update(solution="ABCD", cells=[{"x": x, "y": y} for x, y in ((0, 0), (0, 1), (1, 1), (1, 0))])
check("refused: it read the way its page rules out", any("do not go once round" in f for f in faults(wrong)), faults(wrong))

# Six round a number, and the number's own square: the fill says where in each answer that comes.
def six(number, x, y):
    cells = [{"x": u, "y": v} for u, v in ring_lights.ring(x, y, {"centre": "any"}, ring_lights.SIX)]
    return {**light(number, x, y), "position": dict(cells[0]), "length": 7, "cells": cells}


HEXES = {"id": "listener-1", "dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "startHidden": {"centre": "any"},
         "board": {"shape": "hex"}, "blank": ["o...", "....", "...o", "..oo"],
         "squareLabels": [[""] * 4, ["", "1", "2", ""], ["", "3", "", ""], [""] * 4],
         "entries": [six(1, 1, 1), six(2, 2, 1), six(3, 1, 2)]}
check("rings of six and a middle pass", faults(HEXES) == [], faults(HEXES))
puzzle = copy.deepcopy(HEXES)
# 1 goes B(1,0) C(2,0) A(1,1) D(2,1) E(1,2) F(0,2) G(0,1); 2 goes X(2,2) E A C Y(3,0) D Z(3,1);
# 3 goes P(1,3) Q(0,3) F A D X E.
check("the fill places the middle letter too", ring_lights.turn(
    puzzle, {"1-across": "BCADEFG", "2-across": "XEACYDZ", "3-across": "PQFADXE"}) == [])
first = [[(c["x"], c["y"]) for c in e["cells"]] for e in puzzle["entries"]]
check("in its place in the answer", first == [[(1, 0), (2, 0), (1, 1), (2, 1), (1, 2), (0, 2), (0, 1)],
                                              [(2, 2), (1, 2), (1, 1), (2, 0), (3, 0), (2, 1), (3, 1)],
                                              [(1, 3), (0, 3), (0, 2), (1, 1), (2, 1), (2, 2), (1, 2)]], first)
for e in puzzle["entries"]:
    e["solution"] = "ABCDEFG"
check("solved sixes pass", faults(puzzle) == [], faults(puzzle))

# The same letters in the same squares are one grid, however the answer is read (Listeners 1088, 2754).
check("a word of period four is two ways, not sixteen",
      len(ring_lights.apart(ring_lights.ways(ring_lights.ring(1, 1)), "ABABABAB")) == 2)
ONE = {"1": [(0, 0), (1, 0), (1, 1), (0, 1)]}
found = ring_lights.placings(ONE, {"1": "ABAB"}, None, {(0, 0): "B"})
check("a letter known already settles which", len(found) == 1 and found[0]["1"][0] in ((1, 0), (0, 1)), found)

# What the numbered squares make in some order.
FILL7 = {"1-across": "BCADEFG", "2-across": "XEACYDZ", "3-across": "PQFADXE"}
HUBS = "".join(dict(zip([(1, 0), (2, 0), (1, 1), (2, 1), (1, 2)], "BCADE"))[at] for at in ring_lights.hubs(HEXES))
puzzle = {**copy.deepcopy(HEXES), "startHidden": {"centre": "any", "numbersSpell": "makes a D"}}
check("refused: words the preamble does not print", any("preamble's own words" in f for f in faults(puzzle)), faults(puzzle))
for text, fits in (("E-A, D!", True), ("EAR", False)):
    puzzle = {**copy.deepcopy(HEXES), "startHidden": {"centre": "any", "numbersSpell": text}, "preamble": f"They make {text}"}
    check(f"{text}: unsolved, it passes", faults(puzzle) == [], faults(puzzle))
    check(f"{text}: the numbered squares hold {HUBS}", (ring_lights.turn(puzzle, FILL7) == []) is fits)
    for e, squares in zip(puzzle["entries"], first):
        e.update(solution=FILL7[f"{e['number']}-across"], cells=[{"x": x, "y": y} for x, y in squares])
    check(f"{text}: solved, it is asked again", (ring_lights.spell_faults(puzzle) == []) is fits, ring_lights.spell_faults(puzzle))
# And the extreme-most letters on each side, which are the open squares of the four outer lines. HEXES has eight of them.
SIDES = {at: ch for eid, squares in zip(FILL7, first) for at, ch in zip(squares, FILL7[eid]) if 0 in at or 3 in at}
EDGE = "".join(SIDES.values())
for text, fits in ((f"{EDGE[4:]}, {EDGE[:4]}".lower(), True), ("Z" * len(EDGE), False)):
    puzzle = {**copy.deepcopy(HEXES), "startHidden": {"centre": "any", "sidesSpell": text}, "preamble": f"They make {text}"}
    check(f"{text}: the sides are asked as the fill is laid", (ring_lights.turn(puzzle, FILL7) == []) is fits)
    for e, squares in zip(puzzle["entries"], first):
        e.update(solution=FILL7[f"{e['number']}-across"], cells=[{"x": x, "y": y} for x, y in squares])
    check(f"{text}: and again once solved", (ring_lights.spell_faults(puzzle) == []) is fits, ring_lights.spell_faults(puzzle))
check("refused: sides the preamble does not speak of", ring_lights.spell_faults({**puzzle, "preamble": "Go round."}) != [])

# The preamble's own sentences, as three Listeners print them; words that cannot fill the squares are not taken.
SAYS = ("The letters appearing in the numbered squares may be arranged to form: BEST, I AM IT. It may also be helpful to know "
        "that the six extreme-most letters on each side may be arranged to form: LAUDS A LAGER'S EXTRA GRAVITY.")
check("both sentences are read", ring_lights.said(SAYS, {"numbersSpell": 9, "sidesSpell": 24}) == {
    "numbersSpell": "BEST, I AM IT", "sidesSpell": "LAUDS A LAGER'S EXTRA GRAVITY"})
check("words of another number of letters are not", ring_lights.said(SAYS, {"numbersSpell": 10}) == {})
check("a preamble that says nothing of it gives nothing", ring_lights.said("The numbered squares are empty.", {"numbersSpell": 9}) == {})
found = ring_lights.ways(ring_lights.ring(1, 1, {"centre": "end"}), {"centre": "end"})
check("a centre at either end: 32 ways", len(found) == 32 and all((1, 1) in (w[0], w[-1]) for w in found), len(found))

# A light left blank says nothing of its start, and its hint's answer finds it again.
puzzle = copy.deepcopy(HEXES)
ring_lights.turn(puzzle, FILL7)
blank = puzzle["entries"][1]
laid = copy.deepcopy(blank["cells"])
for e in puzzle["entries"]:
    e["solution"] = None if e is blank else FILL7[f"{e['number']}-across"]
ring_lights.set_cells(blank, ring_lights.unlaid(puzzle, blank))
check("a blank light goes clockwise", ring_lights.light_faults(puzzle, blank, "2") == [] and blank["cells"] != laid)
check("and is laid again from its answer", ring_lights.settled(puzzle, "2-across", "XEACYDZ")["entries"][1]["cells"] == laid)
check("and not from one that fits nowhere", ring_lights.settled(puzzle, "2-across", "QQQQQQQ") is puzzle)

# As many lights clockwise as anticlockwise (`equalWays`, Listener 2807) settles one that reads either way.
EQUAL = "The word for each number may start at any of its eight squares and proceed clockwise or anti-clockwise (an equal number each way)."
apiece = {"1": ring_lights.ring(1, 1), "2": ring_lights.ring(6, 1)}
# VEGETATE turns about its V and G, as in the page: the two may be swapped, and the word runs the other way.
pair = {"1": "ABCDEFGH", "2": "VEGETATE"}
known = {at: ch for at, ch in zip(apiece["1"], pair["1"])}
known.update({at: ch for at, ch in zip(apiece["2"], pair["2"]) if ch not in "VG"})
both = ring_lights.placings(apiece, pair, given=known)
one = ring_lights.placings(apiece, pair, {"equalWays": True}, known)
check("a word that fits both ways is two layouts", len(both) == 2, both)
check("an equal number each way leaves one", len(one) == 1 and ring_lights.senses(apiece["2"], pair["2"])[
    frozenset(zip(one[0]["2"], pair["2"]))] == {"anticlockwise"}, one)
check("a word alike both ways counts for either", ring_lights.equal([{"clockwise"}, {"clockwise", "anticlockwise"}])
      and not ring_lights.equal([{"clockwise"}, {"clockwise"}]) and not ring_lights.equal([{"clockwise"}]))
halves = {"startHidden": {"equalWays": True}, "preamble": EQUAL, "entries": [
    {"number": n, "direction": "across", "length": 8, "cells": [{"x": x, "y": y} for x, y in one[0][str(n)]], "solution": pair[str(n)]} for n in (1, 2)]}
check("half each way passes", ring_lights.spell_faults(halves) == [], ring_lights.spell_faults(halves))
last = copy.deepcopy(halves)
last["entries"][1]["solution"] = None
last["entries"].append({"number": 3, "direction": "across", "length": 8, "cells": [{"x": x, "y": y} for x, y in ring_lights.ring(6, 6)], "solution": None})
last["unclued"] = [{"cells": [{"x": x, "y": y} for x, y in ring_lights.ring(6, 6)[2:5]], "solution": "CBA"}]
check("with others blank a light is laid by its crossings alone", ring_lights.settled(last, "3-across", "ABCDEFGH")["entries"][2]["cells"][:3] == [
    {"x": x, "y": y} for x, y in ring_lights.ring(6, 6)[4:1:-1]])
del last["entries"][2]
last["unclued"] = [{"cells": [{"x": x, "y": y} for (x, y), ch in zip(one[0]["2"], pair["2"]) if ch not in "VG"], "solution": "EETATE"}]
laid = ring_lights.settled(last, "2-across", pair["2"])
check("the last light blank is laid by the count of them all", laid is not last
      and ring_lights.spell_faults({**laid, "entries": [laid["entries"][0], {**laid["entries"][1], "solution": pair["2"]}]}) == [])
over = copy.deepcopy(halves)
ring_lights.set_cells(over["entries"][1], next(w["2"] for w in both if w != one[0]))
for name, puzzle, says in (("more one way", over, "more of the answers go one way"),
                           ("a preamble that does not say it", {**halves, "preamble": "Go clockwise or anti-clockwise."}, "goes with a preamble"),
                           ("a preamble that says it with no key", {**halves, "startHidden": True}, "goes with a preamble"),
                           ("an odd number of lights", {**halves, "entries": halves["entries"][:1]}, "an even number"),
                           ("one way told", {**halves, "startHidden": {"equalWays": True, "way": "clockwise"}}, "an even number")):
    check(f"refused: equal ways with {name}", any(says in f for f in ring_lights.spell_faults(puzzle)), ring_lights.spell_faults(puzzle))

# An unclued light's letters in a fill.
WORDS = {"id": "x-1", "dimensions": {"cols": 2, "rows": 1}, "unclued": [{"cells": [{"x": 0, "y": 0}, {"x": 1, "y": 0}]}], "entries": []}
CELLS = {(0, 0): {"1-down": "A"}}
for name, given, says in (("the letters its crossings have", "AB", None), ("another", "CB", "1-unclued=C, 1-down=A"),
                          ("too few", "A", "fills 1 squares"), ("none", "", None)):
    why = apply_solution.check_unclued(WORDS, {"1-unclued": given}, CELLS)
    check(f"an unclued light given {name}", (why == []) if says is None else says in str(why), why)

# A solve sent back in part keeps the squares the lights that stay were read on.
solved = copy.deepcopy(RINGS)
ring_lights.turn(solved, FILL)
for e in solved["entries"]:
    e["solution"] = FILL[f"{e['number']}-across"]
solved["solutions"] = {"origin": "model", "model": "opus", "date": "2027-01-01", "check": "3 entries"}
unsolved = copy.deepcopy(RINGS)
for e in unsolved["entries"]:
    del e["solution"]
unsolved["solutions"] = {"origin": "unsolved"}
back = reopen_answers.reopen(copy.deepcopy(unsolved), ["3-across"], solved, force=True)
check("the lights that stay keep their squares", back["entries"][:2] == solved["entries"][:2], back["entries"][:2])
check("the light sent back says nothing of its start", back["entries"][2] == unsolved["entries"][2], back["entries"][2])

# Listener 2746: a list headed by its circles, whose answers go end to end round them from a square the solver finds.
SUNNY = "Taken from the sun outwards, circles 1-3 are quotations; circle 2 has the words clued. Contents of circles never overlap."


def circled(**changes):
    rows = {0: "XXXXXX", 1: "EASTSE", 2: "XXX"}
    return {"id": "listener-1", "preamble": SUNNY, "dimensions": {"cols": 6, "rows": 3}, "board": {"shape": "round", "rings": [6, 6, 3]},
            "offGrid": [{"clue": {"text": "a"}, "solution": "AB"}, {"heading": "CIRCLES 2", "clue": {"text": "b"}, "solution": "EAST"},
                        {"clue": {"text": "c"}, "solution": "SE"}],
            "unclued": [{"cells": [{"x": x, "y": y} for x in range(0, 6, 6 // len(row))], "solution": row} for y, row in rows.items()],
            **changes}


turned = circled()
turned["unclued"][1]["solution"] = "TSEEAS"
check("the lines under the heading are the ring's", ring_lights.worded(turned)[0] == {2, 3}, ring_lights.worded(turned))
check("they fill it from any square", not ring_lights.worded_faults(turned) and not ring_lights.worded_faults(circled()), turned)
turned["unclued"][1]["solution"] = "SETSAE"
check("not backwards, and not with a letter wrong", "end to end" in str(ring_lights.worded_faults(turned)), turned)
check("not where the contents may overlap", ring_lights.worded(circled(preamble=SUNNY.replace("never", "may")))[0] == set(), SUNNY)
check("not where a ring is no unclued light", ring_lights.worded(circled(unclued=[]))[0] == set(), "unclued")
check("two rings share the words between them", ring_lights.go_round(["BCA", "FDE"], ["DEF", "ABC"])
      and not ring_lights.go_round(["BCA", "FDE"], ["ABC"]) and not ring_lights.go_round(["BCA"], ["DEF", "ABC"]), "go_round")

sys.exit(1 if fails else 0)
