"""A page whose first row and first column head all the others (`headLetters`, docs/PUZZLE_FORMAT.md; Listener 2028): its numbered
clues are of the lights in those two, whose letters, all different, are the names of the other rows and columns, and each other
clue is lettered as one of them and gives every light of it, in an order the page does not say. Which row or column that is, no
unsolved file says: only the head lights do, once they are filled."""
import re
from collections import Counter

import groups
from full_squares import parts
from unclued_counts import COUNT, number

#: The preamble's words for it, and for how many lights each lettered clue gives.
HEADED = re.compile(r"\b(?:rows?|columns?)\b[^.]{0,60}\bheaded\s+by\s+(?:a\s+)?different\s+letters?\b", re.IGNORECASE)
GIVES = re.compile(rf"\bclues?\s+(?:to|for)\s+{COUNT}\s+(?:lights|words|answers|entries)\b", re.IGNORECASE)


def told(preamble):
    """How many lights each lettered clue of the page gives, as its `preamble` says, or None for a page of another kind."""
    text = " ".join((preamble or "").split())
    said = {number(m[1]) for m in GIVES.finditer(text)} if HEADED.search(text) else set()
    return said.pop() if len(said) == 1 else None


def placed(lights, numbers, lines, preamble):
    """({light: its clue}, the other lines, None) of a page whose reader typed the clues of its head lights among the `lines` that
    name no light, each under its printed number (Listener 2162's "Head-Lights"); ({}, `lines`, None) of any other page, and
    (None, None, why) where such lines are not the head lights', one each. `lights`: {(number, way): squares (row, column)} of the
    grid, `numbers`: {square: printed number}. A head light lies in the first row or column, so its number says its way."""
    named = [line for line in lines if re.fullmatch(r"\d+", line.get("label") or "")]
    if not told(preamble) or not named:
        return {}, lines, None
    way_of = {}
    for (_, way), cells in lights.items():
        if cells[0] in numbers and all(cell[way == "down"] == 0 for cell in cells):
            way_of.setdefault(numbers[cells[0]], []).append((way, len(cells)))
    if sorted(int(line["label"]) for line in named) != sorted(numbers.values()) or any(len(way_of.get(n, ())) != 1 for n in numbers.values()):
        return None, None, "head lights: each printed number wants one clue and one light, in the first row or column"
    clues = {}
    for line in named:
        (way, size), = way_of[int(line["label"])]
        if set(line) - {"label", "clue", "heading"} or parted(line["clue"].get("enumeration")) != size:
            return None, None, f"head lights: the clue {line['label']} does not count its light's {size} squares"
        clues[f"{line['label']}-{way}"] = line["clue"]
    return clues, [line for line in lines if line not in named], None


def parted(count):
    """How many letters a printed `count` ("6", "3,3") comes to, or None."""
    return sum(map(int, re.findall(r"\d+", count))) if count else None


def head_square(puzzle, e):
    """The square (x, y) that heads the row or column of the light `e`; None where `e` lies in the head row or column itself."""
    at, start = puzzle["headLetters"], (e["position"]["x"], e["position"]["y"])
    if e["direction"] == "across":
        return None if start[1] == at["y"] else (at["x"], start[1])
    return None if start[0] == at["x"] else (start[0], at["y"])


def faults(puzzle):
    """What is wrong with `headLetters`: a page whose preamble does not say so; a light of the head row or column with no clue of
    its own, or another one with one or that runs into them; lines that are not one for each headed row and column, each
    under a letter of its own and giving as many answers as each has lights; two equal head letters in the grid; and a light
    answering a line of another letter than the one at the head of its own."""
    if "headLetters" not in puzzle:
        return []
    if puzzle.get("looseClues") is not True or "squareLabels" not in puzzle or "lightPaths" in puzzle or "numberedParts" in puzzle:
        return ["headLetters goes with looseClues and squareLabels, on a grid of plain lights"]
    gives, at, out = told(puzzle.get("preamble")), puzzle["headLetters"], []
    if not gives:
        out.append("headLetters, and the preamble does not say that each row and column is headed by a different letter and how many "
                   "lights a clue gives")
    many, letters = Counter(), {}
    for e in puzzle["entries"]:
        name, head = groups.entry_id(e), head_square(puzzle, e)
        letters.update(zip(groups.cells(e), parts(e)) if e.get("solution") else ())
        if (head is None) == ("lines" in e["clue"]):
            out.append(f"{name}: a light of the head row or column has its own clue, and every other light a lettered line's")
        elif head and any(sq[0] == at["x"] or sq[1] == at["y"] for sq in groups.cells(e)):
            out.append(f"{name}: runs into the head row or column")
        elif head:
            many[e["direction"], head] += 1
    items = puzzle.get("offGrid") or []
    names = [(item.get("label") or "").upper() for item in items]
    if len(set(names)) != len(names) or not all(re.fullmatch("[A-Z]", name) for name in names):
        out.append("headLetters: each clue line has a letter of its own")
    if len(items) != len(many) or {item.get("answers") for item in items} != set(many.values()) or gives and set(many.values()) != {gives}:
        out.append(f"headLetters: {len(items)} lettered clues of {gives} lights each, for {len(many)} rows and columns of "
                   f"{', '.join(map(str, sorted(set(many.values()))))} lights")
    if out:
        return out
    heads = Counter(letters[head] for _, head in many if head in letters)
    if twice := sorted(ch for ch, n in heads.items() if n > 1):
        out.append(f"headLetters: {twice[0]} heads two rows or columns")
    for e in puzzle["entries"]:
        for k in e["clue"].get("lines") or ():
            head = letters.get(head_square(puzzle, e))
            if head and 1 <= k <= len(names) and head != names[k - 1]:
                out.append(f"{groups.entry_id(e)}: answers the line {names[k - 1]}, and {head} is at the head of its "
                           f"{'row' if e['direction'] == 'across' else 'column'}")
    return out
