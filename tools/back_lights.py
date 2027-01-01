"""A page whose few numbered lights run back or up from their numbers (Listener 1914): "U is 'up', B 'back'", and its clues are
labelled "1B", "1U". Every other light is one of the grid's runs between bars, with no number and a loose clue.

A numbered light goes from its number's square to the first bar, the edge, or the square of the next printed number, which it
shares. The run it lies in is then no light of its own, so numbered lights have to fill it. What the preamble says of their
count and lengths, and of the loose clues' ("alternately six and seven"), must be what the grid has: `laid` works the lights out
once, for tools/file_typed_pages.py to file and tools/puzzle_integrity.py to hold a puzzle to (`faults`)."""
import re
from collections import Counter

import reconstruct_grid
from column_words import number_said

QUOTED = r"['\"\u2018\u2019\u201c\u201d]?"
#: The preamble's key to the letters after a number.
SAYS = re.compile(rf"\bU is {QUOTED}up{QUOTED},? (?:and )?B (?:is )?{QUOTED}back{QUOTED}(?!\w)")
#: How many numbered lights there are, and how long they are in the finished diagram.
NUMBERED = re.compile(r"\bclues relate to ([\w-]+) [\w-]+-letter words which become ([\w-]+)-letter words when the diagram is completed\b")
#: The loose clues' lengths, by turns.
TURNS = re.compile(r"\bare,? (?:however, )?alternately ([\w-]+) and ([\w-]+) in the order given\b")
LABEL = re.compile(r"(\d+)([BU])\.?")
WAYS = {"B": ("across", 0, -1), "U": ("down", -1, 0)}


def said(preamble):
    """Whether the `preamble` says that its numbered lights run back and up."""
    return bool(SAYS.search(" ".join((preamble or "").split())))


def walk(rows, at, label):
    """The squares (y, x) of the light `label` ("1B") of a typed grid, or [] where no such number is printed; `at` {number: square}."""
    n, way = LABEL.fullmatch(label).groups()
    direction, dy, dx = WAYS[way]
    if int(n) not in at:
        return []
    y, x = at[int(n)]
    run = next((cells for (_, d), cells in reconstruct_grid.light_cells(rows).items() if d == direction and (y, x) in cells), [])
    out = []
    while (y, x) in run:
        out.append((y, x))
        if len(out) > 1 and (y, x) in at.values():
            break
        y, x = y + dy, x + dx
    return out


def laid(rows, numbers, labels, loose, preamble):
    """({"numbered": {label: squares}, "rest": [(direction, squares)]}, None), or (None, why), of the typed grid `rows`, its printed
    `numbers` {(y, x): number}, the `labels` of the numbered clues and how many `loose` clues there are."""
    text = " ".join((preamble or "").split())
    told, turns = NUMBERED.search(text), TURNS.search(text)
    if not (SAYS.search(text) and told and turns):
        return None, "the preamble does not say how the lights with numbers run and how long they and the others are"
    count, size, *turn = map(number_said, (*told.groups(), *turns.groups()))
    if None in (count, size, *turn):
        return None, "a number in the preamble cannot be read"
    at = {n: cell for cell, n in numbers.items()}
    if sorted(at) != list(range(1, len(numbers) + 1)):
        return None, "the printed numbers are not 1, 2, 3 ... once each"
    if len(set(labels)) != len(labels) or not all(map(LABEL.fullmatch, labels)) or {int(LABEL.fullmatch(lab)[1]) for lab in labels} != set(at):
        return None, "the labelled clues are not one or two for each printed number, back (B) and up (U)"
    walks = {lab: walk(rows, at, lab) for lab in labels}
    if len(walks) != count or {len(cells) for cells in walks.values()} != {size}:
        return None, f"the numbered lights have {[len(c) for c in walks.values()]} squares, where the preamble has {count} of {size}"
    rest = []
    for (_, way), cells in sorted(reconstruct_grid.light_cells(rows).items(), key=lambda kv: (kv[0][1], kv[1][0])):
        filled = {c for lab, walked in walks.items() if WAYS[LABEL.fullmatch(lab)[2]][0] == way for c in walked}
        if not filled & set(cells):
            rest.append((way, cells))
        elif not set(cells) <= filled:
            return None, f"the {way} run from {cells[0]} is a numbered light's in part alone"
    if Counter(len(cells) for _, cells in rest) != Counter(turn[k % 2] for k in range(loose)):
        return None, f"the {len(rest)} lights with no number are not of the lengths of {loose} clues, {turn[0]} and {turn[1]} by turns"
    return {"numbered": walks, "rest": rest}, None


def entry(number, way, cells, **more):
    """A light's entry; one with a `label` has its `cells`, in the order its answer is entered, and a plain run needs none."""
    return {"number": number, "direction": way, "position": {"x": cells[0][1], "y": cells[0][0]}, "length": len(cells),
            **({"cells": [{"x": x, "y": y} for y, x in cells]} if "label" in more else {}), **more, "solution": None}


def squares(light):
    """The squares [(y, x)] of an `entry`."""
    if "cells" in light:
        return [(c["y"], c["x"]) for c in light["cells"]]
    (x, y), down = (light["position"]["x"], light["position"]["y"]), light["direction"] == "down"
    return [(y + k * down, x + k * (not down)) for k in range(light["length"])]


def puzzle_of(puzzle, rows, lines, numbers, preamble):
    """(the unsolved `puzzle`, its grid's bare build, with this page's lights and clue `lines`, None), or (None, why)."""
    named = [line for line in lines if "label" in line]
    loose = [line for line in lines if "label" not in line]
    if lines[:len(named)] != named or not loose:
        return None, "the numbered clues do not stand before the loose ones"
    labels = [line["label"].rstrip(".") for line in named]
    found, why = laid(rows, numbers, labels, len(loose), preamble)
    if why:
        return None, why
    entries = [entry(int(lab[:-1]), WAYS[lab[-1]][0], found["numbered"][lab], label=lab, clue=line["clue"]) for lab, line in zip(labels, named)]
    entries += [entry(k, way, cells, unnumbered=True, clue={"lines": []}) for k, (way, cells) in enumerate(found["rest"], len(numbers) + 1)]
    puzzle["entries"] = sorted(entries, key=lambda e: (e["direction"], e["number"]))
    puzzle.update({"preamble": preamble, "lightPaths": "line", "sharedLights": True, "looseClues": True, "offGrid": [dict(line) for line in loose],
                   "squareLabels": [[str(numbers.get((y, x), "")) for x in range(len(row))] for y, row in enumerate(rows)]})
    return puzzle, None


def faults(puzzle, rows):
    """Why the lights of a `puzzle` whose preamble `said` so are not those its typed grid `rows` and printed numbers give."""
    numbers = {(y, x): int(v) for y, row in enumerate(puzzle.get("squareLabels") or []) for x, v in enumerate(row) if v}
    kept = {e["label"]: e for e in puzzle["entries"] if e.get("label")}
    found, why = laid(rows, numbers, list(kept), len(puzzle.get("offGrid") or []), puzzle.get("preamble"))
    if why:
        return [why]
    want = {(int(lab[:-1]), WAYS[lab[-1]][0]): cells for lab, cells in found["numbered"].items()}
    want.update({(k, way): cells for k, (way, cells) in enumerate(found["rest"], len(numbers) + 1)})
    got = {(e["number"], e["direction"]): squares(e) for e in puzzle["entries"]}
    return [f"{n}-{way}: its squares are not those the page's numbers and bars give" for n, way in sorted(want.keys() | got.keys())
            if want.get((n, way)) != got.get((n, way))]
