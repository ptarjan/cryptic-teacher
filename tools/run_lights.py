"""A page whose clues name their lights by the two end squares of each straight run, along the names printed at the grid's
edges: "(A1-E1)", or "(A3-C1)+(G1-I3)" for an answer over two runs (Listener 1103; Listener 1306 is filed the same way).
The diagram prints no number and no bar, so the labels alone say the lights, and each printed count proves its own.

Such a page may also list clues by the columns' names alone, under a heading of the rows they go down: "a", "b", "c" ... under
"1-6", and again under "7-12" (Listener 2533). The light is that part of the column, labelled by its end squares as the others are
("a1-a6"), the list is a `clueGroups` heading, and a clue with no printed count is held by its list, which has to go through the
columns in order.

The words that page does not clue are trodden over the squares by printed footprints, "from a3 to a10": walk() has their squares
from the prints themselves (`drawn`)."""
import math
import re

import count_notes
import drawn_art
import enumeration
import puzzle_integrity
from groups import entry_id

RUN = r"\([A-Za-z]?\d{1,2}[A-Za-z]?-[A-Za-z]?\d{1,2}[A-Za-z]?\)"
RUNS = re.compile(rf"{RUN}(?:\+{RUN})*")
#: One run with no brackets round it, "a1-m1" or "a4-a8": both ends in one row, or in one column.
BARE_RUN = re.compile(r"(?i)([a-z])(\d{1,2})-(?:\1\d{1,2}|[a-z]\2)")
#: Whole rows the preamble calls one quotation, which no clue leads to.
QUOTED = re.compile(r"\bLines ([A-Z](?:, [A-Z])*,? and [A-Z]), reading from left to right, are an? [^.]*\bquotation\b")

#: The unclued words that go on foot from one square to another, by prints drawn on the squares between.
WALKED = re.compile(r"\bproceed\b[^.]*? from ([A-Za-z]\d{1,2}) to ([A-Za-z]\d{1,2})\b")
#: A print whose toe is this near to straight up or down does not say which way its row goes.
UPRIGHT = 0.3


def run_label(line):
    """A clue line's label as puzzle_integrity.runs_named reads it ("a3-c1+g1-i3"), or None where it is no such label."""
    label = re.sub(r"\s*[\u2012-\u2014-]\s*", "-", line.get("label") or "").replace(" ", "")
    return re.sub(r"[()]", "", label) if RUNS.fullmatch(label) or BARE_RUN.fullmatch(label) else None


#: The rows a list's clues go down, as its heading has them: "1-6", or "Clues\u2014mixed: 7-12".
ROWS_HEADED = re.compile(r"(?:^|: )(\d{1,2})\s?[\u2012-\u2014-]\s?(\d{1,2})$")


def headed_rows(lines):
    """[("1", "6") or None] of clue `lines`: the rows the heading each line stands under says."""
    out, rows = [], None
    for line in lines:
        if line.get("heading"):
            found = ROWS_HEADED.search(line["heading"])
            rows = found and found.groups()
        out.append(rows)
    return out


def run_labels(lines):
    """[label] of clue `lines` as run_label has them, a column's name alone taking the rows its list's heading says ("a1-a6");
    None for a line named by neither."""
    return [run_label(line) or (f"{line['label']}{rows[0]}-{line['label']}{rows[1]}"
                                if rows and re.fullmatch("[A-Za-z]", line.get("label") or "") else None)
            for line, rows in zip(lines, headed_rows(lines))]


def named_by_runs(lines):
    """Whether the page's clue `lines` (the `offGrid` items of loose_of) name their lights so: every line that has an answer, and
    one of them at least by its squares."""
    clued = [label for line, label in zip(lines, run_labels(lines)) if not line.get("noAnswer")]
    return bool(clued) and all(clued) and any(run_label(line) for line in lines if not line.get("noAnswer"))


def column_lists(lines, edges):
    """Why a list headed by rows does not go through the columns in order, one clue to each, or None."""
    names, lists = (edges.get("top") or {}).get("labels") or [], {}
    for line, rows in zip(lines, headed_rows(lines)):
        if rows and not line.get("noAnswer") and not run_label(line):
            lists.setdefault(rows, []).append(line["label"])
    for (first, last), labels in lists.items():
        if labels != names:
            return f"the list headed {first}-{last} has clues for {', '.join(labels)}, not one for each column in order"
    return None


def laid(puzzle):
    """Whether `puzzle` is one puzzle_body laid: each light with a clue is called by the runs its squares make."""
    clued = [e for e in puzzle["entries"] if e["clue"].get("text")]
    return bool(clued) and "edgeLabels" in puzzle and puzzle.get("lightPaths") == "listed" and all(
        puzzle_integrity.runs_named(puzzle["edgeLabels"], e.get("label") or "") == [(c["x"], c["y"]) for c in e.get("cells") or ()] for e in clued)


def walk(drawn, edges, preamble):
    """([(x, y)] or None, None): the squares the words of a WALKED preamble go through, or (None, why they are not known). Each
    `shapes` group of the page's `drawn` is a footprint, its middle where it is put and its toe to the right before it is turned.
    The prints go along row after row, the way the toes of each row point."""
    if not (said := WALKED.search(preamble or "")):
        return None, None
    rows = {}
    for shape in drawn or ():
        for copy in drawn_art.copies(shape) if "shapes" in shape else ():
            a, b, _, _, x, y = drawn_art.times(copy, drawn_art.placed(shape))
            toe = a / math.hypot(a, b)
            row = rows.setdefault(math.floor(y), {})
            if math.floor(x) in row:
                return None, f"held: two footprints in column {math.floor(x) + 1} of row {math.floor(y) + 1}"
            row[math.floor(x)] = 0 if abs(toe) < UPRIGHT else 1 if toe > 0 else -1
    if not rows:
        return None, f"held: the preamble's words go from {said[1]} to {said[2]}, and no footprints are seen"
    squares = []
    for y, row in sorted(rows.items()):
        if len(way := set(row.values()) - {0}) != 1:
            return None, f"held: the footprints of row {y + 1} do not point one way"
        squares += [(x, y) for x in sorted(row, reverse=way == {-1})]
    ends = [puzzle_integrity.square_named(edges, at) for at in said.groups()]
    if ends != [squares[0], squares[-1]] or len(rows) != max(rows) - min(rows) + 1:
        return None, f"held: the footprints do not go row by row from {said[1]} to {said[2]}"
    return squares, None


def puzzle_body(lines, edges, rows, preamble, drawn=None):
    """({the puzzle's lights, and how they are named}, None) of a page named_by_runs, or (None, why it is held). `edges` is its
    `edgeLabels`, `rows` the grid as typed, `drawn` its art."""
    if not edges:
        return None, "held: each clue names its light by squares, and no edgeLabels of the page are seen"
    if {c for row in rows for c in row} != {"."}:
        return None, "held: each clue names its light by squares, and the typed grid has bars or blocks"
    if why := column_lists(lines, edges):
        return None, f"held: {why}"
    trodden, why = walk(drawn, edges, preamble)
    if why:
        return None, why
    entries, taken, apart, groups = [], set(), [], []
    for line, label in zip(lines, run_labels(lines)):
        if line.get("heading"):
            groups.append({"heading": line["heading"], "lights": []})
        if line.get("noAnswer"):
            apart.append({"clue": line["clue"], "noAnswer": True})
            continue
        clue = count_notes.parted(line["clue"])
        cells = puzzle_integrity.runs_named(edges, label)
        if not cells or any(y >= len(rows) or x >= len(rows[0]) for x, y in cells):
            return None, f"held: {line['label']} names no straight runs of the grid"
        if len(set(cells)) < len(cells) or tuple(cells) in taken:
            return None, f"held: {line['label']} takes a square twice, or is another clue's light"
        # a list headed by rows, each clue its column's (column_lists), may print no count
        if (clue.get("enumeration") or run_label(line)) and sum(enumeration.counts(clue.get("enumeration") or "")) != len(cells):
            return None, f"held: {line['label']} has {len(cells)} squares, not the count its clue prints"
        taken.add(tuple(cells))
        entries.append(light(len(entries) + 1, cells, label, clue))
        if groups:
            groups[-1]["lights"].append(entry_id(entries[-1]))
    if said := QUOTED.search(preamble or ""):
        names = (edges.get("left") or {}).get("labels") or []
        for name in re.findall(r"\b[A-Z]\b", said[1]):
            if name not in names:
                return None, f"held: the preamble's line {name} is no row of the grid"
            cells = [(x, names.index(name)) for x in range(len(rows[0]))]
            entries.append(light(len(entries) + 1, cells, name, {"text": "", "missing": True}))
    return {"lightPaths": "listed", "noNumbers": True, "edgeLabels": edges, "entries": entries,
            **({"sharedLights": True} if shared(entries) else {}), **({"clueGroups": groups} if groups else {}),
            **({"unclued": [{"cells": [{"x": x, "y": y} for x, y in trodden], "note": "The way the footprints go"}]} if trodden else {}),
            **({"looseClues": True, "offGrid": apart} if apart else {})}, None


def shared(entries):
    """Whether two of `entries` along one row, or one column, have a square in common and neither lies inside the other. A run
    aslant crosses the lights it meets, whatever its `direction` says."""
    rows = [{(c["x"], c["y"]) for c in e["cells"]} for e in entries]
    held = [(k, next(iter(a))[k], a) for a in rows for k in (0, 1) if len({c[k] for c in a}) == 1]
    return any(line[:2] == other[:2] and line[2] & other[2] and line[2] - other[2] and other[2] - line[2]
               for n, line in enumerate(held) for other in held[n + 1:])


def light(number, cells, label, clue):
    """The entry of one light: across where it starts along a row, else down."""
    (x, y), (_, then) = cells[:2]
    return {"number": number, "direction": "across" if y == then else "down", "position": {"x": x, "y": y}, "length": len(cells),
            "cells": [{"x": u, "y": v} for u, v in cells], "label": label, "clue": clue, "solution": None}
