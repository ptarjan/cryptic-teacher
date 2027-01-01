"""A page whose clues each fill half a column, under a number printed outside the frame (Listener 1711): "Each clue applies to its
apposite half-column in the frame; clues 1-32 to the upper half (lines 1-9), and clues 33-64 to the lower half (lines 9-17)."

The numbers along the top are the upper half-columns', those along the bottom the lower ones', and those at the left the lines'. A
half-column is a light of all its open squares, the line both halves share among them. The lines the preamble tells of are
`unclued`. A wrong page is refused: the numbers at each edge have to be those the preamble names, in order, and the counts
each clue prints have to fill its half-column, which a black square shortens.

Only the lines the preamble tells of cross such lights, so the page is let off the share of crossed squares a grid needs
(apply_solution.check_geometry), and only where two readers' typings of the grid are on record and are this one (read_alike)."""
import hashlib
import re
from pathlib import Path

import enumeration

SAYS = re.compile(r"\bEach clue applies to its apposite half-column in the frame; clues (\d+)-(\d+) to the upper half \(lines (\d+)-(\d+)\), "
                  r"and clues (\d+)-(\d+) to the lower half \(lines (\d+)-(\d+)\)")
LINES = re.compile(r"(?<=[.!?] )Lines? (\d+)(?: and (\d+))? (?!is shared\b)")

#: The grids settled from evidence, which settled_grid.record writes: puzzle, method, share alike, by whom, the files and their hashes, the words.
SETTLED = Path(__file__).resolve().parent / "data" / "settled_grids.tsv"


def said(preamble):
    """[(first clue, last, first line, last)] of the upper half and the lower, or None."""
    found = SAYS.search(" ".join((preamble or "").replace("\u2013", "-").split()))
    return found and [tuple(map(int, found.group(*part))) for part in ((1, 2, 3, 4), (5, 6, 7, 8))]


def laid(rows, edges, lines, preamble):
    """({"entries", "unclued"}, None) of the page whose .grid is `rows`, its `edgeLabels` `edges` and its clues `lines`; or (None, why)."""
    halves, wide = said(preamble), len(rows[0])
    (first, last, top, shared), (then, final, again, bottom) = halves
    want = {"top": range(first, last + 1), "bottom": range(then, final + 1), "left": range(top, bottom + 1)}
    if set("".join(rows)) - set(".#") or (top, bottom) != (1, len(rows)) or shared != again or not last - first == final - then == wide - 1:
        return None, "the grid is not of the lines and the half-columns the preamble counts"
    if set(edges) != set(want) or any(edges[side].get("labels") != [*map(str, want[side])] for side in want):
        return None, "the numbers at the edges are not those the preamble gives the half-columns and the lines"
    if [line.get("label") for line in lines] != [str(n) for n in [*want["top"], *want["bottom"]]]:
        return None, "the clues are not numbered as the half-columns are"
    entries = []
    for line in lines:
        n = int(line["label"])
        x, (high, low) = (n - first, (top, shared)) if n <= last else (n - then, (again, bottom))
        cells = [{"x": x, "y": y} for y in range(high - 1, low) if rows[y][x] != "#"]
        if sum(enumeration.counts(line["clue"].get("enumeration") or "")) != len(cells):
            return None, f"{n}: the counts its clue prints do not fill the {len(cells)} squares of its half-column"
        entries.append({"number": n, "direction": "down", "label": str(n), "position": cells[0], "length": len(cells), "cells": cells,
                        "clue": line["clue"], "solution": None})
    told = sorted({int(n) for m in LINES.finditer(" ".join(preamble.split())) for n in m.groups() if n})
    return {"entries": entries, "unclued": [
        {"cells": [{"x": x, "y": n - 1} for x in range(wide) if rows[n - 1][x] != "#"], "note": f"Line {n}"} for n in told]}, None


def puzzle_of(built, rows, edges, lines, preamble):
    """(the puzzle `built` (file_gale_listener.build) with the half-columns for lights, None), or (None, why it is held)."""
    body, why = laid(rows, edges, lines, preamble)
    if why:
        return None, f"held: half-columns: {why}"
    return {**{k: v for k, v in built.items() if k != "unnumberedRuns"}, "lightPaths": "listed", "noNumbers": True, "sharedLights": True,
            "edgeLabels": edges, **body}, None


def faults(puzzle, rows):
    """What is wrong with the lights of a puzzle whose preamble says they are half-columns, `rows` its .grid."""
    if not said(puzzle.get("preamble")):
        return []
    lines = [{"label": e.get("label"), "clue": e["clue"]} for e in puzzle["entries"]]
    body, why = laid(rows, puzzle.get("edgeLabels") or {}, lines, puzzle["preamble"])
    squares = lambda lights: [light.get("cells") for light in lights or ()]
    if not why and any(squares(body[key]) != squares(puzzle.get(key)) for key in body):
        why = "the lights are not the half-columns and the lines the preamble tells of"
    return [f"half-columns: {why}"] if why else []


def read_alike(puzzle, table=None):
    """Whether `puzzle` is a right page of half-columns whose grid two readers typed alike: every line SETTLED has of it is two
    `readings`, and the hash of each one's .grid file is that of the puzzle's own squares."""
    if not said(puzzle.get("preamble")) or "bars" in puzzle:
        return False
    white = {(c["x"], c["y"]) for e in puzzle["entries"] for c in e.get("cells") or ()}
    wide, high = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    rows = ["".join(".#"[(x, y) not in white] for x in range(wide)) for y in range(high)]
    own = hashlib.sha256("".join(f"{row}\n" for row in rows).encode()).hexdigest()[:16]
    lines = [line.split("\t") for line in (table or SETTLED).read_text(encoding="utf-8").splitlines()]
    held = [(line[1], [proof.split()[-1] for proof in line[4].split(", ")]) for line in lines if line[0] == puzzle.get("id")]
    return bool(held) and all(one == ("readings", [own, own]) for one in held) and not faults(puzzle, rows)
