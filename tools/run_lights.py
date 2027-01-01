"""A page whose clues name their lights by the two end squares of each straight run, along the names printed at the grid's
edges: "(A1-E1)", or "(A3-C1)+(G1-I3)" for an answer over two runs (Listener 1103; Listener 1306 is filed the same way).
The diagram prints no number and no bar, so the labels alone say the lights, and each printed count proves its own."""
import re

import enumeration
import puzzle_integrity

RUN = r"\([A-Za-z]?\d{1,2}[A-Za-z]?-[A-Za-z]?\d{1,2}[A-Za-z]?\)"
RUNS = re.compile(rf"{RUN}(?:\+{RUN})*")
#: Whole rows the preamble calls one quotation, which no clue leads to.
QUOTED = re.compile(r"\bLines ([A-Z](?:, [A-Z])*,? and [A-Z]), reading from left to right, are an? [^.]*\bquotation\b")
#: A count with a note of the setter's printed after it: "It is twice \u2014\u2014. (5) [Shortest spelling.]"
NOTED = re.compile(r"(.*\S) \((\d{1,2})\) (\[[^\[\]]+\])")


def counted(clue):
    """`clue` with its count taken from before a NOTED note, which stays in its words; any other clue as it is."""
    m = None if clue.get("enumeration") else NOTED.fullmatch(clue["text"])
    return {**clue, "text": f"{m[1]} {m[3]}", "enumeration": m[2]} if m else clue


def run_label(line):
    """A clue line's label as puzzle_integrity.runs_named reads it ("a3-c1+g1-i3"), or None where it is no such label."""
    label = re.sub(r"\s*[\u2012-\u2014-]\s*", "-", line.get("label") or "").replace(" ", "")
    return re.sub(r"[()]", "", label) if RUNS.fullmatch(label) else None


def named_by_runs(lines):
    """Whether the page's clue `lines` (the `offGrid` items of loose_of) name their lights so: every line that has an answer."""
    clued = [line for line in lines if not line.get("noAnswer")]
    return bool(clued) and all(map(run_label, clued))


def laid(puzzle):
    """Whether `puzzle` is one puzzle_body laid: each light with a clue is called by the runs its squares make."""
    clued = [e for e in puzzle["entries"] if e["clue"].get("text")]
    return bool(clued) and "edgeLabels" in puzzle and puzzle.get("lightPaths") == "listed" and all(
        puzzle_integrity.runs_named(puzzle["edgeLabels"], e.get("label") or "") == [(c["x"], c["y"]) for c in e.get("cells") or ()] for e in clued)


def puzzle_body(lines, edges, rows, preamble):
    """({the puzzle's lights, and how they are named}, None) of a page named_by_runs, or (None, why it is held). `edges` is its
    `edgeLabels`, `rows` the grid as typed."""
    if not edges:
        return None, "held: each clue names its light by squares, and no edgeLabels of the page are seen"
    if {c for row in rows for c in row} != {"."}:
        return None, "held: each clue names its light by squares, and the typed grid has bars or blocks"
    entries, taken, apart = [], set(), []
    for line in lines:
        if line.get("noAnswer"):
            apart.append({"clue": line["clue"], "noAnswer": True})
            continue
        label, clue = run_label(line), counted(line["clue"])
        cells = puzzle_integrity.runs_named(edges, label)
        if not cells or any(y >= len(rows) or x >= len(rows[0]) for x, y in cells):
            return None, f"held: {line['label']} names no straight runs of the grid"
        if len(set(cells)) < len(cells) or tuple(cells) in taken:
            return None, f"held: {line['label']} takes a square twice, or is another clue's light"
        if sum(enumeration.counts(clue.get("enumeration") or "")) != len(cells):
            return None, f"held: {line['label']} has {len(cells)} squares, not the count its clue prints"
        taken.add(tuple(cells))
        entries.append(light(len(entries) + 1, cells, label, clue))
    if said := QUOTED.search(preamble or ""):
        names = (edges.get("left") or {}).get("labels") or []
        for name in re.findall(r"\b[A-Z]\b", said[1]):
            if name not in names:
                return None, f"held: the preamble's line {name} is no row of the grid"
            cells = [(x, names.index(name)) for x in range(len(rows[0]))]
            entries.append(light(len(entries) + 1, cells, name, {"text": "", "missing": True}))
    return {"lightPaths": "listed", "edgeLabels": edges, "entries": entries, **({"offGrid": apart} if apart else {})}, None


def light(number, cells, label, clue):
    """The entry of one light: across where it starts along a row, else down."""
    (x, y), (_, then) = cells[:2]
    return {"number": number, "direction": "across" if y == then else "down", "position": {"x": x, "y": y}, "length": len(cells),
            "cells": [{"x": u, "y": v} for u, v in cells], "label": label, "clue": clue, "solution": None}
