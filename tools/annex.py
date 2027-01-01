"""A second grid the page prints beside its numbered one, empty, with no number in it and no clue to its rows (`annex`,
docs/PUZZLE_FORMAT.md), for words the solver works out: Listener 2283's "annex words". A letter the page
prints in one of its squares (Listener 2162: "the line starting 'Q'") is one of the puzzle's `printed` letters.

`annex` is its rectangle in the puzzle's grid and the name the page gives it, or a list of them where the page prints several
(Listener 2592: a row above the diagram and one beneath), each with a name of its own. Art (`drawn`) may stand on the numbered grid, and
reaches none of them. Its rows, top to bottom, are `unclued` lights, whose
answers a fill gives as "1-unclued"; its columns are no lights. The numbered grid is judged as if the annex were not there
(reconstruct_grid.grid_of has its squares black), so its lights and numbers are those of the same page without one.
"""
import re

import groups

KEY = "annex"
#: What a page called "annex" is not: a grid with lights, squares or drawing of another kind, or one told by its parts.
NOT_WITH = ("board", "openGrid", "numberedParts", "solid", "startHidden", "noClueList", "edgeLabels", "finish")
#: The keys that hold a string or a list a row, a sign a square, with what stands for nothing in each.
ROW_KEYS = {"bars": ".", "blank": ".", "dotted": ".", "dashedBars": ".", "unruled": ".", "squareLabels": ""}
#: The keys that hold squares {x, y}.
SQUARE_KEYS = ("marked", "unnumberedRuns", "printed", "fullSquares")
#: The word for it where the page prints no heading over it.
NAME = "Annex"


def holds(annex, x, y):
    return annex["x"] <= x < annex["x"] + annex["cols"] and annex["y"] <= y < annex["y"] + annex["rows"]


def each(puzzle):
    """The puzzle's annexes: one, or the list of them."""
    said = puzzle.get(KEY) or []
    return said if isinstance(said, list) else [said]


def area(a):
    return {(x, y) for y in range(a["y"], a["y"] + a["rows"]) for x in range(a["x"], a["x"] + a["cols"])}


def squares(puzzle):
    """The squares (x, y) of the rectangles of the puzzle's `annex`, none where it has none."""
    return set().union(*map(area, each(puzzle)))


def lights(puzzle, a):
    """[(unclued id, light)] of the rows of the annex `a`, top to bottom."""
    return [(uid, light) for uid, light in groups.unclued(puzzle) if any(holds(a, x, y) for x, y in groups.cells(light))]


def without(puzzle, rows):
    """The grid `rows` (reconstruct_grid.light_cells' form) with the annex's squares black: the numbered grid alone."""
    if KEY not in puzzle:
        return rows
    out = squares(puzzle)
    return tuple("".join("#" if (x, y) in out else ch for x, ch in enumerate(row)) for y, row in enumerate(rows))


def beyond(puzzle, axis):
    """The columns (`axis` "x") or rows ("y") of a puzzle with an annex that hold no square of the numbered grid's: the annex's own
    and white paper alone. None of them for any other puzzle."""
    if KEY not in puzzle:
        return set()
    out, lines = squares(puzzle), puzzle.get("blank") or []
    lines = lines if axis == "y" else list(zip(*lines, strict=True))
    return {k for k, line in enumerate(lines) if all(ch == "o" or ((j, k) if axis == "y" else (k, j)) in out for j, ch in enumerate(line))}


def faults(puzzle):
    """What is wrong with `annex`: each is a rectangle of the grid apart from the numbered one and any other, with nothing printed in it,
    whose every row is one `unclued` light, left to right, the rows in order. Any other square of it, and each square about it, is white
    paper (`blank`). Several have a name each, and no art (`drawn`) reaches one."""
    if KEY not in puzzle:
        return []
    if other := [key for key in NOT_WITH if key in puzzle]:
        return [f"annex goes with no {other[0]}"]
    names = [a["name"] for a in each(puzzle)]
    out = ["annex: two have one name"] if len(set(names)) != len(names) else []
    for k, a in enumerate(each(puzzle)):
        if any(area(a) & area(b) for b in each(puzzle)[:k]):
            return [*out, "annex: two share a square"]
        out += _faults_of(puzzle, a)
    return out


def _faults_of(puzzle, a):
    import drawn_art
    size, mine = puzzle["dimensions"], area(a)
    if any(x >= size["cols"] or y >= size["rows"] for x, y in mine):
        return ["annex is not in the grid"]
    rows = [groups.cells(light) for _, light in lights(puzzle, a)]
    lit, out = {at for row in rows for at in row}, []
    if [row[0][1] for row in rows] != list(range(a["y"], a["y"] + a["rows"])) or any(
            row != [(row[0][0] + k, row[0][1]) for k in range(len(row))] for row in rows) or not lit <= mine:
        out.append(f"annex: its {a['rows']} rows are not an unclued light each, from left to right and in order")
    entered = {at for e in puzzle["entries"] for at in groups.cells(e)}
    if mine & entered:
        out.append("annex: a numbered light runs in it")
    paper = puzzle.get("blank") or []
    about = {(x + dx, y + dy) for x, y in mine for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} | mine
    if bare := sorted((x, y) for x, y in about - lit if 0 <= x < size["cols"] and 0 <= y < size["rows"]
                      and not (paper and paper[y][x] == "o")):
        out.append(f"annex: the square {bare[0]} in it or beside it is not white paper")
    printed = [(x, y) for x, y in sorted(mine) if (puzzle.get("squareLabels") or [[""] * size["cols"]] * size["rows"])[y][x]
               or (puzzle.get("bars") or ["." * size["cols"]] * size["rows"])[y][x] != "."]
    if printed:
        out.append(f"annex: a number or a bar is printed at {printed[0]}, and its squares are empty")
    for shape in puzzle.get("drawn") or ():
        xs, ys = zip(*drawn_art.points_of(shape), strict=True)
        if min(xs) < a["x"] + a["cols"] and max(xs) > a["x"] and min(ys) < a["y"] + a["rows"] and max(ys) > a["y"]:
            out.append(f"annex: the art drawn on the page reaches {a['name']!r}")
            break
    return out


# ------------------------------------------------------------ as readers type it

BESIDE = re.compile(r"beside: *(right|left|below|above) +(-?\d{1,2})", re.IGNORECASE)
NAMED = re.compile(r"name: *(\S.*)", re.IGNORECASE)
#: A row of squares: "." empty, "#" none, a capital the letter printed in it. One with no empty square has nothing for the solver.
ROW = re.compile(r"(?=.*\.|#+$)[.#A-Z]{1,40}")


def read(text):
    """([{"name", "side", "level", "rows"}], None) of a reader's <id>.annex, or (None, why). A name or a place after the rows of one
    grid begins the next."""
    out = []
    for line in filter(None, map(str.strip, text.splitlines())):
        row, name, beside = ROW.fullmatch(line), NAMED.fullmatch(line), BESIDE.fullmatch(line)
        if not out or not row and out[-1]["rows"]:
            out.append({"name": NAME, "side": None, "level": 0, "rows": []})
        one = out[-1]
        if name and one["name"] == NAME:
            one["name"] = " ".join(name[1].split())
        elif beside and not one["side"]:
            one["side"], one["level"] = beside[1].lower(), int(beside[2])
        elif row:
            one["rows"].append(line)
        else:
            return None, f"no line of an .annex file: {line[:60]!r}"
    for one in out:
        if not one["side"]:
            return None, "it does not say where the grid stands (\"beside: right 0\")"
        if not one["rows"] or len(set(map(len, one["rows"]))) != 1:
            return None, "its rows are not all of one length"
        if odd := [k for k, row in enumerate(one["rows"], 1) if not re.fullmatch(r"#*[.A-Z]+#*", row)]:
            return None, f"its row {odd[0]} is not one run of squares"
    return out, None


def typed(texts):
    """(what the readers' <id>.annex files `texts` say (None for a reader with none), None); (None, None) where nobody typed one; or
    (None, why it is held): it wants two readers, all alike."""
    if not any(texts):
        return None, None
    said = [read(text) if text else (None, "a reader typed no .annex") for text in texts]
    if why := next((why for _, why in said if why), None):
        return None, f"held: .annex: {why}"
    if len(said) < 2 or any(s != said[0] for s in said):
        return None, "held: the grid beside the numbered one wants two readers who type the .annex alike"
    return said[0][0], None


def laid(puzzle, said):
    """(`puzzle` with the annexes the readers `said` (typed) about its numbered grid, a line of white paper between, None), or (None, why)."""
    if other := [key for key in NOT_WITH if key in puzzle]:
        return None, f"held: .annex: no such grid is laid beside a page with {other[0]}"
    out, at, size, placed = puzzle, (0, 0), puzzle["dimensions"], []    # `at`: where the numbered grid's first square now is
    for one in said:
        out, right, down, a = _beside(out, one, at, size)
        at = at[0] + right, at[1] + down
        placed = [*({**p, "x": p["x"] + right, "y": p["y"] + down} for p in placed), a]
    out[KEY] = placed if len(placed) > 1 else placed[0]
    return out, next((f"held: {why}" for why in faults(out)), None)


def _beside(puzzle, said, at, main_size):
    """(`puzzle` with one more empty grid, how far all else moved right and down, the grid's own rectangle)."""
    size, rows, level = puzzle["dimensions"], said["rows"], said["level"]
    high, wide = len(rows), len(rows[0])
    x, y = {"right": (main_size["cols"] + 1, level), "left": (-wide - 1, level), "below": (level, main_size["rows"] + 1), "above": (level, -high - 1)}[said["side"]]
    right, down = max(0, -x - at[0]), max(0, -y - at[1])
    x, y = x + at[0] + right, y + at[1] + down
    cols, tall = max(size["cols"] + right, x + wide), max(size["rows"] + down, y + high)

    def moved(at):
        return {**at, "x": at["x"] + right, "y": at["y"] + down}
    out = {**puzzle, "dimensions": {"cols": cols, "rows": tall}}
    main = {(u + right, v + down) for u in range(size["cols"]) for v in range(size["rows"])}
    lit = [[(x + u, y + v) for u, ch in enumerate(row) if ch != "#"] for v, row in enumerate(rows)]
    for key, nothing in {**ROW_KEYS, "blank": "."}.items():
        if key != "blank" and not isinstance(puzzle.get(key), list):
            continue
        was = puzzle.get(key) or [nothing * size["cols"]] * size["rows"]
        grown = [[was[v - down][u - right] if (u, v) in main else nothing for u in range(cols)] for v in range(tall)]
        if key == "blank":
            white = main | {square for row in lit for square in row}
            grown = [[ch if (u, v) in white else "o" for u, ch in enumerate(row)] for v, row in enumerate(grown)]
        out[key] = grown if key == "squareLabels" else ["".join(row) for row in grown]
    for key in SQUARE_KEYS:
        if key in puzzle:
            out[key] = [moved(square) for square in puzzle[key]]
    if given := [{"x": x + u, "y": y + v, "letter": ch} for v, row in enumerate(rows) for u, ch in enumerate(row) if ch not in ".#"]:
        out["printed"] = [*out.get("printed", ()), *given]
    if "headLetters" in puzzle:
        out["headLetters"] = moved(puzzle["headLetters"])
    if "drawn" in puzzle and (right or down):   # its places are in squares from the corner of the whole grid
        out["drawn"] = [{"shapes": [{k: v for k, v in shape.items() if k != "layer"}], "at": [right, down], **({"layer": shape["layer"]} if "layer" in shape else {})}
                        for shape in puzzle["drawn"]]
    out["entries"] = [{**e, "position": moved(e["position"]), **({"cells": [moved(c) for c in e["cells"]]} if "cells" in e else {})}
                      for e in puzzle["entries"]]
    out["unclued"] = [{**light, "cells": [moved(c) for c in light["cells"]]} for light in puzzle.get("unclued") or ()] + [
        {"cells": [{"x": u, "y": v} for u, v in row], "note": f"{said['name']}, row {k}"} for k, row in enumerate(lit, 1)]
    return out, right, down, {"name": said["name"], "x": x, "y": y, "cols": wide, "rows": high}
