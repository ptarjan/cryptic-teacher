"""A light that the page's words let run either of two ways (`otherCells`, docs/PUZZLE_FORMAT.md). On a page whose clues are named by
printed numbers (Listeners 1339 and 1380: "three numbers will suffice to show the running of the words") two ways of the printed
count may pass the same numbers, and nothing printed says which is the word's. `cells` is one and `otherCells` the other: unsolved,
the earlier in reading order comes first, which says nothing; solved, `cells` is the way the other lights' letters settled."""
import itertools
import re

import groups
import ring_lights
import tiles
from groups import entry_id

KEY = "otherCells"

#: What the preamble says of a name that shows how its light runs.
RUNNING = re.compile(r"\bnumbers\s+will\s+suffice\s+to\s+show\s+the\s+running\s+of\s+the\s+words\b", re.I)


def ordered(ways):
    """`ways`, lists of squares, in the reading order of the squares where they part."""
    return sorted(ways, key=lambda way: [(y, x) for x, y in way])


def routes(e):
    """The two ways of light `e`, in reading order; [its squares] for any other light."""
    return ordered([groups.cells(e), [(c["x"], c["y"]) for c in e[KEY]]]) if KEY in e else [groups.cells(e)]


def lay(e, route):
    """Put light `e` on `route`, one of its two, in place, the other beside it."""
    if KEY in e and groups.cells(e) != route:
        e[KEY] = [{"x": x, "y": y} for x, y in groups.cells(e)]
        ring_lights.set_cells(e, route)


def faults(puzzle):
    """What is wrong with the lights of two ways: each way passes the numbers of the light's name, from side to side, and is as
    long as the other."""
    out, held = [], [e for e in puzzle.get("entries") or [] if KEY in e]
    if not held:
        return out
    board, dims = puzzle.get("board") or {}, puzzle["dimensions"]
    if board.get("shape") != "tiles" or not puzzle.get("squareLabels") or not RUNNING.search(puzzle.get("preamble") or ""):
        return [f"{entry_id(e)}: {KEY} is for a board of tiles whose preamble says numbers show the running of its words" for e in held]
    has = tiles.corners(board, dims["cols"], dims["rows"])
    for e in held:
        one, two = routes(e)
        name = (e.get("label") or "").split("-")
        if one == two or len(one) != len(two) or (one[0], one[-1]) != (two[0], two[-1]):
            out.append(f"{entry_id(e)}: {KEY} is another way between the same two cells, of as many cells")
        elif any(len(set(way)) != len(way) or not set(way) <= set(has) or not all(tiles.follows(board, has, a, b) for a, b in itertools.pairwise(way))
                 for way in (one, two)):
            out.append(f"{entry_id(e)}: a way of it does not go from cell to cell beside it")
        elif len(name) == 3 and not all(tiles.past_numbers(puzzle, {**e, "cells": [{"x": x, "y": y} for x, y in way]}) for way in (one, two)):
            out.append(f"{entry_id(e)}: a way of it does not pass the numbers of its name, {e['label']}")
        elif not e.get("solution") and groups.cells(e) != one:
            out.append(f"{entry_id(e)}: an unsolved light of two ways lists the earlier in reading order first: nobody has found which it is")
    return out


def _fitting(open_, words, given):
    """[{light id: way}] of every choice of ways for the lights `open_` that puts one letter in each square, `words` in them and `given` about them."""
    found = []
    for ways in itertools.product(*(routes(e) for e in open_)):
        letters = dict(given)
        if all(letters.setdefault(at, ch) == ch for e, way in zip(open_, ways) for at, ch in zip(way, words[entry_id(e)])):
            found.append((letters, {entry_id(e): way for e, way in zip(open_, ways)}))
    return [found[0][1]] if found and all(letters == found[0][0] for letters, _ in found) else [ways for _, ways in found]


def _given(puzzle, words, besides):
    """{square: letter} of the lights with an answer, in `words` or their own, but those of ids `besides`. Two that clash are the crossings' to tell."""
    out = {}
    for eid, e in [*((entry_id(e), e) for e in puzzle["entries"]), *groups.unclued(puzzle)]:
        if eid not in besides:
            out.update(zip(groups.cells(e), words.get(eid) or e.get("solution") or ""))
    return out


def turn(puzzle, words):
    """Lay, in place, each light of two ways that `words` ({light id: its letters}) answers on the way the other letters settle;
    [what is wrong] where they leave none or more than one."""
    open_ = [e for e in puzzle["entries"] if KEY in e and len(words.get(entry_id(e)) or "") == len(e[KEY])]
    if not open_:
        return []
    ids = {entry_id(e) for e in open_}
    found = _fitting(open_, words, _given(puzzle, words, ids))
    if len(found) != 1:
        names = ", ".join(e.get("label") or entry_id(e) for e in open_)
        return [f"{names}: neither way the page leaves agrees with the other letters" if not found else
                f"{names}: the other letters fit both ways the page leaves. The answer of an unclued light through the squares "
                "they differ in (\"1-unclued\") says which"]
    for e in open_:
        lay(e, found[0][entry_id(e)])
    return []


def settled(puzzle, eid, word):
    """`puzzle` with its unsolved light `eid` laid, in a copy, on the one way that the solved lights' letters leave `word`; `puzzle`
    itself for any other light, and None where both ways or neither stand open."""
    entry = next(e for e in puzzle["entries"] if entry_id(e) == eid)
    if KEY not in entry or entry.get("solution"):
        return puzzle
    found = _fitting([entry], {eid: word}, _given(puzzle, {}, {eid})) if len(word) == len(entry[KEY]) else []
    if len(found) != 1:
        return None
    lay(laid := dict(entry), found[0][eid])
    return {**puzzle, "entries": [laid if e is entry else e for e in puzzle["entries"]]}
