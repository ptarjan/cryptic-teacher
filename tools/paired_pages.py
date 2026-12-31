"""File a typed page whose every numbered clue is two, side by side, for two lights a half-turn apart, in either order
(Listener 3197): "1 (1, 42) <both clues> (4;4)". Which clue is whose is the solver's to find, so each line has `answers: 2` and the
two lights as its `among`, and the lights name no line.

Its lettered clues, typed in the .loose, are for no light: the page prints their letters along one row, which is a light with no clue
and no number, and each answer goes in jumbled, down the squares centred on its letter (tools/line_squares.py)."""
import re

import enumeration
import line_squares
import unclued_counts
from grid_lights import light_cells

SAYS = re.compile(r"\bclue\s+is\s+really\s+two\s+clues\s+side\s+by\s+side\b[^.]*\bsymmetrically\s+opposite\b", re.IGNORECASE)
EITHER = re.compile(r"\beither\s+answer\s+may\s+be\s+clued\s+first\b", re.IGNORECASE)
#: "all of seven letters", the size of a lettered clue's answer, and where it goes.
SIZE = re.compile(r"\blettered\s+clues\s+are\s+all\s+of\s+(\w+)\s+letters\b", re.IGNORECASE)
CENTRED = re.compile(r"\bjumbled\s+form\s+vertically\s+in\s+the\s+(\w+)\s+consecutive\s+squares\s+of\s+which\s+the\s+appropriate\s+"
                     r"lettered\s+square\s+is\s+the\s+central\s+one\b", re.IGNORECASE)
LABEL = re.compile(r"\((\d+),\s*(\d+)\)\s*(\S.*)")


def unfolded(clues, lights):
    """`clues` ({light: (text, count)}, a reader's list) with each clue of two as one for each of its two `lights` ({light: its
    squares}), where its counts are their lengths in one order or the other: which clue is whose is not told."""
    out = {}
    for key, (text, count) in clues.items():
        m, way = LABEL.fullmatch(text or ""), key.split("-")[1]
        pair = [f"{m[1]}-{way}", f"{m[2]}-{way}"] if m else []
        sizes = sorted(sum(enumeration.counts(part)) for part in (count or "").split(";"))
        if pair and pair[0] == key and all(lid in lights and lid not in out for lid in pair) and sizes == sorted(len(lights[lid]) for lid in pair):
            out.update({lid: (m[3], str(len(lights[lid]))) for lid in pair})
        else:
            out[key] = (text, count)
    return out


def lettered(lines, letters, preamble, rows):
    """(the `offGrid` items of the page's lettered clue `lines`, None), or (None, why): each letter of `letters` ({(y, x): letter})
    has one line, whose answer fills the squares the preamble says."""
    if sorted(line.get("label") or "" for line in lines) != sorted(letters.values()):
        return None, f"lettered clues {''.join(line.get('label') or '?' for line in lines)}, and {''.join(sorted(letters.values())) or 'no letters'} seen in the grid"
    if not lines:
        return [], None
    size, centred = SIZE.search(preamble), CENTRED.search(preamble)
    if not size or not centred or size[1].lower() != centred[1].lower() or not (n := unclued_counts.number(size[1])) or not n % 2:
        return None, "the preamble does not say in which squares the lettered answers go"
    at, out = {letter: cell for cell, letter in letters.items()}, []
    for line in lines:
        run = line_squares.along(at[line["label"]], "down", n, n // 2)
        if any(not (0 <= y < len(rows)) or rows[y][x] == "#" for y, x in run) or line.get("noAnswer"):
            return None, f"the clue {line['label']} has no {n} squares round its letter"
        out.append({**line, "cells": line_squares.points(run), "jumbled": True})
    return out, None


def puzzle_of(built, clues, rows, loose, numbers, preamble, marked):
    """(the unsolved puzzle, None) of such a page, or (None, why). `built`: the puzzle of its grid under the grid's own numbers;
    `clues`: {"1-across": clue} as typed; `loose`: its lettered lines; `numbers`: {(y, x): number} as printed; `marked`: the marks two
    readers saw."""
    said = " ".join((preamble or "").split())
    if not SAYS.search(said) or not EITHER.search(said):
        return None, "the preamble does not say each clue is two, in either order"
    letters = {(m["y"], m["x"]): m["text"] for m in marked if m.get("text")}
    at, bare = {}, []
    for (_, way), cells in light_cells(rows).items():
        if cells[0] in numbers:
            at[f"{numbers[cells[0]]}-{way}"] = cells
        else:
            bare.append(cells)
    if stray := set(numbers.values()) - {int(k.split("-")[0]) for k in at}:
        return None, f"printed numbers with no light: {sorted(stray)}"
    if [sorted(cells) for cells in bare] != ([sorted(letters)] if letters else []):
        return None, f"lights with no printed number that are not the lettered squares: {[cells[0] for cells in bare]}"
    high, wide, lines, named = len(rows), len(rows[0]), [], set()
    for key in sorted(clues, key=lambda k: (k.endswith("down"), int(k.split("-")[0]))):
        number, way = key.split("-")
        text, count, pair = clues[key].get("text") or "", clues[key].get("enumeration") or "", clues[key].get("group") or []
        if not pair and (m := LABEL.fullmatch(text)):   # the filer has read the label off as the clue's `group`, or it stands in its words
            text, pair = m[3], [f"{m[1]}-{way}", f"{m[2]}-{way}"]
        if len(pair) != 2 or pair[0] != key or pair[1].split("-")[1] != way:
            return None, f"{key} does not open on its two numbers"
        sizes = [sum(enumeration.counts(part)) for part in count.split(";")]
        if pair[0] == pair[1] or any(lid not in at or lid in named for lid in pair):
            return None, f"{key} names no two free lights: {pair}"
        if {(high - 1 - y, wide - 1 - x) for y, x in at[pair[0]]} != set(at[pair[1]]):
            return None, f"{key} names lights that are not opposite: {pair}"
        if sorted(sizes) != sorted(len(at[lid]) for lid in pair):
            return None, f"{key} counts {sizes} letters for lights of {[len(at[lid]) for lid in pair]}"
        named.update(pair)
        head = {} if any(line["among"][0].endswith(way) for line in lines) else {"heading": way.title()}
        clue = {k: v for k, v in clues[key].items() if k != "group"}
        lines.append({**head, "label": f"{number}, {pair[1].split('-')[0]}", "clue": {**clue, "text": text}, "answers": 2, "among": pair})
    if lost := sorted(set(at) - named):
        return None, f"lights no clue names: {lost}"
    items, why = lettered(loose, letters, said, rows)
    if why:
        return None, why
    kept = []
    for e in built["entries"]:
        if (number := numbers.get((e["position"]["y"], e["position"]["x"]))) is not None:
            kept.append({**e, "number": number, "clue": {"lines": []}})
    kept.sort(key=lambda e: (e["direction"], e["number"]))
    return {**built, "preamble": preamble, "entries": kept, "looseClues": True, "offGrid": [*lines, *items],
            "squareLabels": [[str(numbers.get((y, x), "")) for x in range(wide)] for y in range(high)],
            **({"unclued": [{"cells": line_squares.points(cells)} for cells in bare]} if bare else {})}, None
