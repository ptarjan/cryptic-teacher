"""Files a typed page whose board of shaped cells says itself where its lights are, for tools/typed_boards.py: two readers type
its clues whole (--boards DIR/<reader>/listener-<n>.json) and its board as two alike rows of listener_boards_eye.tsv.

The row is the puzzle's `board` (docs/PUZZLE_FORMAT.md) with, where the page has them, what is not the board's own (READ_ONLY):
`headings`, over its clue lists in their order; `numbers`, {"12": [x, y]}, where each is printed; `blank`, as in the puzzle
file; `marked`, the same; `lights`, {"12-across": [[x, y], ...]}, a light that does not run as `runs` has it; and `unclued`, the
lights with no clue, each by its name or its cells. `noClueList` is a page of a diagram and a preamble alone. `embedded` is a
`crossed` page whose numbered squares each have their word in the square and the four hexagons about it. `rounds` is one whose
words go round the squares, {"Line 1": [1, 2, 3], ...}: each heading over the clues, and the squares its clues are for.
`circles` is a page of radial lights whose other clues are words round its rings, {"Circle 1 (outermost)": ["unnumbered-1", ...], ...}:
each heading over them and its clues in the page's order, one heading to each ring from the outermost in
(`headings` then has the one over the numbered clues).
`cubes` is a block of cubes each drawn as its top and four sides, {"across": [["a", "b"], ["g", "h"]], "down": [...]}: the letters
at the two ends of the words along its edges, top before bottom and left before right (`headings` has one over the edge words, the top faces and the cubes).
`icosahedron` is its surface printed flat with two spirals of words, {"black": [[x, y], ...], "X": {"1": [x, y], ...}, "Y": {...}}:
the black triangles, and those with a number in their upper part (X) and in their lower (Y), x in half sides from the left end of the bottom row
of the belt (nets.Icosahedron). `headings` has the one over each list.
`dodecahedron` is the net of one, {"ways": {"1": "clockwise", ...}}, the way each face's arrow goes (`dodecahedron_board`).

A clue is typed under its own name, with "-2" or "-3" after it in the second or the third list that has that name."""
import itertools
import math
import re
from collections import Counter

import groups
import nets
import reel_boards
import ring_lights
import source_rows
import tiles

#: The boards of reel_boards.py, by the key a row types each as, and what `startHidden` says of its lights beside the way round.
REELS = {"pinwheels": {"centre": "any"}, "halved": {"centre": "any"}, "honeycomb": {}}
#: The figures of figure_pages.py, by the key a row names each by.
FIGURES = ("wheels", "stars", "clock", "lattice", "blocks", "pyramid", "patches", "football", "globe", "hexagram", "dial", "wall", "cards", "cardiagram", "grids", "hexagons", "masonry", "lettered", "flower", "carousel", "magic", "brain", "hands", "loops")
READ_ONLY = {"preamble", *REELS, "headings", "numbers", "blank", "marked", "lights", "unclued", "noClueList", "embedded", "triangles", "rounds", "dodecahedron", "boxes", "ways", "circles", "cubes", "icosahedron", *FIGURES}
#: The size of the grid each net's own keys say, or None where the row must (`size`, [columns, rows]).
SIZED = {"isometric": lambda b: (max(nets.solid(b)[:2]), 2 * nets.solid(b)[2] + 2 + nets.solid(b)[1])}


class Held(Exception):
    """Why a page is not filed."""


def light(number, way, cells, clue, **more):
    """One unsolved entry; a plain run of its way states no cells."""
    plain = groups.straight(cells) == way and cells[0] == min(cells)
    return {"number": number, "direction": way, "position": {"x": cells[0][0], "y": cells[0][1]}, "length": len(cells),
            **({} if plain else {"cells": [{"x": x, "y": y} for x, y in cells]}), "clue": clue, "solution": None, **more}


def worded(clue):
    text, count = clue
    return {"text": text, **({"enumeration": count} if count else {})}


def loose(lights, last):
    """The entries of {name: (way, cells, more)} no clue is printed at, numbered after `last` as `unnumbered` lights are; and
    {name: its id}."""
    order = sorted(lights, key=lambda k: (lights[k][0], lights[k][1][0][::-1]))
    out, ids = [], {}
    for n, name in enumerate(order, last + 1):
        way, cells, more = lights[name]
        out.append(light(n, way, cells, {"lines": []}, unnumbered=True, **more))
        ids[name] = f"{n}-{way}"
    return out, ids


def same_names(clues, names):
    if odd := sorted(set(clues) ^ set(names)):
        raise Held(f"the clues and the lights of the board are not the same: {odd[:6]}")


def round_rule(preamble, **more):
    """The `startHidden` of a page whose lights go round, by its preamble's words."""
    from typed_boards import CLOCKWISE, EITHER_WAY
    either = EITHER_WAY.search(preamble or "")
    if not either and not CLOCKWISE.search(preamble or ""):
        raise Held("the preamble does not say which way a light goes round")
    return {"squares": "light", **more, **({} if either else {"way": "clockwise"})}


def pentagons(clues, preamble, grid, cols, rows):
    """Level hexagons, row by row down the page; the upright ones between them, column by column; and the edges, which no
    words of the page number, so each of their clues is for one of them."""
    wide, deep = cols // 2, rows // 2

    def block(x, y):
        return [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
    level = sorted(((i, j) for i in range(wide) for j in range(deep)), key=lambda at: (sum(at), at[0]))
    upright = sorted(((i, j) for i in range(wide - 1) for j in range(deep - 1)), key=lambda at: (at[0] - at[1], sum(at)))
    edges = {"top right": ("across", [(x, 0) for x in range(cols)], {}), "lower right": ("down", [(cols - 1, y) for y in range(rows)], {}),
             "lower left": ("across", [(x, rows - 1) for x in reversed(range(cols))], {}),
             "top left": ("down", [(0, y) for y in reversed(range(rows))], {})}
    same_names(clues, [str(n) for n in range(1, len(level) + 1)] + [f"{n}-2" for n in range(1, len(upright) + 1)] + [f"{n}-3" for n in range(1, 5)])
    entries = [light(n, "across", block(2 * i, 2 * j), worded(clues[str(n)])) for n, (i, j) in enumerate(level, 1)]
    entries += [light(n, "down", block(2 * i + 1, 2 * j + 1), worded(clues[f"{n}-2"])) for n, (i, j) in enumerate(upright, 1)]
    more, ids = loose(edges, len(level))
    lines = [{"label": str(n), "clue": worded(clues[f"{n}-3"]), "among": sorted(ids.values())} for n in range(1, 5)]
    heads = headings(grid, 3)
    lines[0] = {"heading": heads[2], **lines[0]}
    return {"startHidden": round_rule(preamble), "looseClues": True, "entries": entries + more, "offGrid": lines,
            "clueGroups": [{"heading": heads[0], "lights": [f"{n}-across" for n in range(1, len(level) + 1)]},
                           {"heading": heads[1], "lights": [f"{n}-down" for n in range(1, len(upright) + 1)]}]}


def embedded(clues, preamble, grid, cols, rows):
    """A numbered square in each octagon of a `crossed` net, four hexagons about it: one letter of its word goes in the
    square, which one the solver finds, and the rest clockwise round it, or either way (`startHidden`), as the preamble must say."""
    import ring_lights
    either = re.search(r"\bentered\s+in\s+order\s+in\s+clockwise\s+or\s+anti-?clockwise\s+fashion\b", preamble, re.IGNORECASE)
    if not either and not re.search(r"\bwritten\s+clockwise\b", preamble, re.IGNORECASE):
        raise Held("the preamble does not say the letters are written clockwise")
    wide, deep = cols // 2, rows // 2
    same_names(clues, [str(n) for n in range(1, wide * deep + 1)])
    rule = {"squares": "compass", "centre": "any", **({} if either else {"way": "clockwise"})}
    entries, labels = [], [[""] * cols for _ in range(rows)]
    for n in range(1, wide * deep + 1):
        j, i = divmod(n - 1, wide)
        x, y = 2 * i + 1, 2 * j + 1
        labels[y][x] = str(n)
        entries.append(light(n, "across", ring_lights.ring(x, y, rule), worded(clues[str(n)])))
    laid = {"preamble": preamble, "dimensions": {"cols": cols, "rows": rows}, "squareLabels": labels, "entries": entries}
    rule.update(ring_lights.said(preamble, {"sidesSpell": len(ring_lights.sides(laid))}))
    square = ring_lights.word_square(laid)
    return {"startHidden": rule, "squareLabels": labels, "entries": entries, **({"unclued": [square]} if square else {})}


def reels(clues, preamble, grid, made):
    """A light round each shape of a board of reel_boards.py (REELS), the cell its number is printed in the last of its cells. The clues are
    known by the page's own names for the lights. `headings` are the titles over its lists, which each say how long their words are:
    "Corners (7 letters)"."""
    kind, lights = made["kind"], made["lights"]
    same_names(clues, lights)
    rule = round_rule(preamble, **REELS[kind])
    cols, rows = made["size"]
    laid = ring_lights.rule_of({"startHidden": rule, "board": made["board"]})
    entries, labels = [], [[""] * cols for _ in range(rows)]
    for n, (name, cells) in enumerate(lights.items(), 1):
        entries.append(light(n, "across", ring_lights.clockwise(cells, laid), worded(clues[name]), **({} if name == str(n) else {"label": name})))
        if name.isdigit():
            x, y = cells[-1]
            labels[y][x] = name
    if odd := [name for name, cells in lights.items() if clues[name][1] and total(clues[name][1]) != len(cells)]:
        raise Held(f"clue {odd[0]} counts {clues[odd[0]][1]} letters, and its light has {len(lights[odd[0]])} cells")
    lists = []
    for head in grid.get("headings") or ():
        long = re.search(r"\((\d+) letters\)", head)
        lists.append({"heading": head, "lights": [f"{n}-across" for n, name in
                                                 sorted((n, name) for n, name in enumerate(lights, 1) if long and len(lights[name]) == int(long[1]))]})
    if lists and sorted(len(g["lights"]) for g in lists) != sorted(Counter(map(len, lights.values())).values()):
        raise Held("the headings do not say how long the words under each are, a length for each")
    return {**({"clueGroups": lists} if lists else {}), "startHidden": rule, "squareLabels": labels, "entries": entries, **({"edgesMatch": made["met"]} if made.get("met") else {})}


def reel_board(grid):
    """{"kind", "board", "size", "lights", "met"} of a row that types one of REELS, or None."""
    for kind in REELS:
        if kind in grid:
            try:
                board, lights, *met = getattr(reel_boards, kind)(grid[kind])
            except (ValueError, TypeError) as why:
                raise Held(f"`{kind}`: {why}") from None
            size = board.pop("size")
            return {"kind": kind, "board": board, "size": size, "lights": lights, "met": met[0] if met else None}
    return None


def rounds(clues, preamble, grid, cols, rows, typed_labels):
    """A word in the four hexagons about each numbered square of a `crossed` net, which holds its number alone. The clues stand
    under the headings of `rounds`, as many to each as it has squares and in no order; a square under none has no clue."""
    if not re.search(r"\bclockwise\b", preamble, re.IGNORECASE):
        raise Held("the preamble does not say the letters go clockwise")
    wide, deep = cols // 2, rows // 2
    under = grid["rounds"]
    told = [n for of in under.values() for n in of]
    if len(set(told)) != len(told) or not set(told) <= set(range(1, wide * deep + 1)):
        raise Held("`rounds` names a square twice, or one the board has not")
    if len(clues) != len(told):
        raise Held(f"{len(clues)} clues for the {len(told)} squares of `rounds`")
    rule = {"squares": "compass", "way": "clockwise"}
    entries, labels = [], [[""] * cols for _ in range(rows)]
    for n in range(1, wide * deep + 1):
        j, i = divmod(n - 1, wide)
        x, y = 2 * i + 1, 2 * j + 1
        labels[y][x] = str(n)
        entries.append(light(n, "across", ring_lights.ring(x, y, rule), {"lines": []} if n in told else {"missing": True}))
    lines, rest = [], iter(clues.items())
    for heading, of in under.items():
        for k, n in enumerate(of):
            name, clue = next(rest)
            for said in typed_labels:
                if name in said and not said[name].startswith(heading):
                    raise Held(f"clue {name} is typed under {said[name]!r}, and `rounds` has it under {heading!r}")
            letter = "" if name.startswith("unnumbered") else name.split("-")[0]
            lines.append({**({"heading": heading} if not k else {}), **({"label": letter} if letter else {}),
                          "clue": worded(clue), "among": [f"{m}-across" for m in of]})
    return {"startHidden": rule, "squareLabels": labels, "entries": entries, "offGrid": lines, "looseClues": True}


def without_headings(preamble, heads):
    """`preamble` without the lines that are headings of the clue lists, or all of them in a row at its end: one reader types them
    there, one with the clues."""
    if heads:
        preamble = preamble.removesuffix(" " + " ".join(heads))
    return "\n".join(line for line in preamble.split("\n") if line.strip().rstrip(":") not in heads)


def headings(grid, *many):
    heads = grid.get("headings") or []
    if len(heads) not in many:
        raise Held(f"`headings` are the {' or '.join(map(str, many))} titles over the page's clue lists")
    return heads


def diamonds(clues, preamble, grid, cols, rows):
    """A numbered light in each square, its diamond's letter among the four round it; and under the letters of the lines
    between the squares, one clue each to the four triangles about every corner along a level line, or about the middle of every
    side along an upright one."""
    wide, deep = cols // 3, rows // 3
    level, upright = [chr(65 + k) for k in range(deep - 1)], [chr(65 + k) for k in range(deep - 1, deep + wide - 2)]
    same_names(clues, [f"{n}-across" for n in range(1, wide * deep + 1)] + [name.lower() for name in level + upright])
    entries, labels = [], [[""] * cols for _ in range(rows)]
    for n in range(1, wide * deep + 1):
        y, x = (3 * v for v in divmod(n - 1, wide))
        labels[y + 1][x + 1] = str(n)
        entries.append(light(n, "across", [(x, y), (x + 2, y), (x + 2, y + 2), (x, y + 2), (x + 1, y + 1)], worded(clues[f"{n}-across"]), label=str(n)))
    small = {f"{name}{c + 1}": ("across", [(3 * c + 2, 3 * r + 2), (3 * c + 3, 3 * r + 2), (3 * c + 3, 3 * r + 3), (3 * c + 2, 3 * r + 3)])
             for r, name in enumerate(level) for c in range(wide - 1)}
    small |= {f"{name}{r + 1}": ("across", [(3 * c + 2, 3 * r), (3 * c + 3, 3 * r), (3 * c + 3, 3 * r + 2), (3 * c + 2, 3 * r + 2)])
              for c, name in enumerate(upright) for r in range(deep)}
    more, ids = loose({k: (*v, {"label": k}) for k, v in small.items()}, len(entries))
    lines = []
    for name in level + upright:
        lights = [i for k, i in ids.items() if k[0] == name]
        lines.append({"label": name, "clue": worded(clues[name.lower()]), **({"answers": len(lights)} if len(lights) > 1 else {}),
                      "among": sorted(lights, key=lambda i: int(i.split("-")[0]))})
    drawn = [{"words": name, "at": [-wide - 0.45, 2 * (k + 1) - deep], "size": 0.4} for k, name in enumerate(level)]
    drawn += [{"words": name, "at": [2 * (k + 1) - wide, -deep - 0.45], "size": 0.4} for k, name in enumerate(upright)]
    return {"startHidden": round_rule(preamble, centre="any"), "looseClues": True, "squareLabels": labels,
            "entries": entries + more, "offGrid": lines, "drawn": drawn}


def isometric(clues, preamble, grid, cols, rows):
    """Three barred grids on one solid. The k-th clue of a list is for the k-th light of one of the other two, but for the
    first and the last, which are for its own."""
    found, order = runs(grid, cols, rows, 2), ("south", "west", "plan")
    lights = {name: [(way, cells) for way in ("across", "down") for cells in sorted((c for w, c in found if w == way), key=lambda c: c[0][::-1])
                     if nets.face(*cells[0], grid)[0] == name] for name in order}
    ways = {name: [way for way, _ in got] for name, got in lights.items()}
    if any(w != ways["south"] for w in ways.values()):
        raise Held("the bars do not make as many lights each way on the three sides: " + ", ".join(
            f"{name} {w.count('across')} across and {w.count('down')} down" for name, w in ways.items()))
    names = [f"{k}-{way}" for k, way in enumerate(ways["south"], 1)]
    same_names(clues, [name + tail for tail in ("", "-2", "-3") for name in names])
    entries, ids = loose({(name, k): (way, cells, {"label": f"{name} {k}"}) for name in order for k, (way, cells) in enumerate(lights[name], 1)}, 0)
    heads, lines = headings(grid, 3, 6), []
    for g, (own, tail) in enumerate(zip(order, ("", "-2", "-3"), strict=True)):
        for k, name in enumerate(names, 1):
            text, count = clues[name + tail]
            of = [own] if k in (1, len(names)) else [other for other in order if other != own]
            if count and not any(total(count) == len(lights[other][k - 1][1]) for other in of):
                raise Held(f"list {g + 1}, clue {k}: its count ({count}) is that of no light it may be for")
            first = k == 1 or len(heads) == 6 and name.endswith("down") and names[k - 2].endswith("across")
            at = g if len(heads) == 3 else 2 * g + name.endswith("down")
            lines.append({**({"heading": heads[at]} if first else {}), "label": str(k), "clue": worded((text, count)),
                          "among": [ids[other, k] for other in of]})
    return {"looseClues": True, "entries": entries, "offGrid": lines}


def total(count):
    return sum(map(int, re.findall(r"\d+", count)))


def runs(grid, cols, rows, least, apart=()):
    """[(way, cells)] of the lights the bars leave: across from cell to cell along a row of the grid, down along a column and,
    on a shield, from the last cell of one that bends into the cell on the middle line. The cells `apart` are in none."""
    board = {k: v for k, v in grid.items() if k not in READ_ONLY and k != "doc"}
    blank = grid.get("blank")
    has = {(x, y): q for (x, y), q in tiles.corners(board, cols, rows).items() if not (blank and blank[y][x] == "o") and (x, y) not in apart}
    shut = {frozenset(((x, y), (u, v))) for x, y, u, v in grid.get("bars") or ()}

    def after(at, way):
        x, y = at
        if way == "across":
            ways = [next(((u, y) for u in range(x + 1, cols) if (u, y) in has), None)]
        else:
            ways = [(x, y + 1), *([(cols // 2, y + 1)] if board.get("net") == "shield" and (x, y + 1) not in has else [])]
        to = next((to for to in ways if to in has), None)
        return to if to and tiles.follows(board, has, at, to) and frozenset((at, to)) not in shut else None
    out = []
    for way in ("across", "down"):
        following = {at: to for at in has if (to := after(at, way))}
        for at in sorted(set(has) - set(following.values()), key=lambda at: at[::-1]):
            cells = [at]
            while cells[-1] in following:
                cells.append(following[cells[-1]])
            if len(cells) >= least:
                out.append((way, cells))
    return out


#: A light's own name, and the R of a page whose key says it is entered backwards.
NAMED = re.compile(r"(\d+)-(across|down)")
#: One clue for two lights, either entered backwards: "29R & 22", its count that of both (Listener 1690).
LINKED = re.compile(r"(\d+)\s*(R?)\.?\s*&\s*(\d+)\s*(R?)\.?")
#: A light named by the numbers in its first square and its last: "41-39", which `lights` gives the cells of.
FROM_TO = re.compile(r"\d+-\d+")


def boxes(clues, preamble, grid, cols, rows):
    """A table of boxes, one to each letter the page names (`boxes`: {"names", "figures"}), its clues sums of the letters
    that stand at no box (docs/PUZZLE_FORMAT.md, Listener 2341)."""
    names, room = grid["boxes"]["names"], cols * rows
    if len(set(names)) != room or len(names) != room:
        raise Held(f"{len(set(names))} boxes are named, and the board has {room}")
    if not re.search(r"\btwo[- ]digit\b", preamble):
        raise Held("the preamble does not say that a box holds two digits")
    known = set(names)
    for name, (text, count) in clues.items():
        if count or "=" not in text or not known & set(re.findall(r"[A-Za-z]", text)):
            raise Held(f"clue {name} is no sum of the boxes' letters")
    places = [(n % cols, n // cols) for n in range(room)]
    return {"numeric": True, "squaresHold": "two digits", "oneSquareLights": True, "looseClues": True,
            "squareLabels": [names[y * cols:(y + 1) * cols] for y in range(rows)],
            **({"figures": grid["boxes"]["figures"]} if grid["boxes"].get("figures") else {}),
            "entries": [light(n, "across", [at], {"lines": []}, label=name) for n, (name, at) in enumerate(zip(names, places, strict=True), 1)],
            "offGrid": [{"label": name, "noAnswer": True, "clue": worded(clue)} for name, clue in clues.items()]}


def cubes(clues, preamble, grid, cols, rows, labels):
    """A square block of cubes numbered along its rows, each its top and the four sides it shares with the next ones: a word along
    each edge of the block and each row of tops, and one to each cube, its letters in any order and one of them on the bottom, which is not drawn."""
    if not nets.CUBES.search(preamble):
        raise Held("the preamble does not say that the diagram is the nets of cubes")
    n, heads, ends = cols // 2, headings(grid, 3), grid["cubes"]
    if cols != rows or cols % 2 == 0 or [len(ends.get(way, ())) for way in ("across", "down")] != [2, 2]:
        raise Held("`cubes` is a square of them, and the letters at the ends of two edges each way")
    tops = {k: (2 * ((k - 1) % n) + 1, 2 * ((k - 1) // n) + 1) for k in range(1, n * n + 1)}
    names, edges, rows_ = [[""] * cols for _ in range(rows)], [], []
    for k, (x, y) in tops.items():
        names[y][x] = str(k)
    for way, pairs in ends.items():
        for far, pair in zip((0, cols - 1), pairs, strict=True):
            cells = [(k, far) if way == "across" else (far, k) for k in range(1, cols, 2)]
            for (x, y), letter in zip((cells[0], cells[-1]), pair, strict=True):
                names[y][x] = letter
            edges.append((pair[0], way, cells, "-".join(pair)))
    for k in range(1, n * n + 1, n):
        rows_.append((str(k), "across", [tops[m] for m in range(k, k + n)], f"{k}-{k + n - 1}"))
    of_cube = {k: f"{k}-2" if k % n == 1 else str(k) for k in tops}
    same_names(clues, [name for name, *_ in edges + rows_] + list(of_cube.values()))
    entries, lists = [], []
    for title, words, first in zip(heads, (sorted(edges), rows_), (n * n + 1, None)):
        for k, (name, way, cells, label) in enumerate(words):
            if labels.get(name, label) != label:
                raise Held(f"clue {name} is labelled {labels[name]!r}, and its word runs {label}")
            entries.append(light(first + k if first else int(name), way, cells, worded(clues[name]), label=label))
        lists.append({"heading": title, "lights": [f"{e['number']}-{e['direction']}" for e in entries[-len(words):]]})
    lines = [{**({"heading": heads[2]} if k == 1 else {}), "label": str(k), "clue": worded(clues[of_cube[k]]), "jumbled": True, "unseen": 1,
              "cells": [{"x": x + i, "y": y + j} for i, j in ((0, 0), (0, -1), (1, 0), (0, 1), (-1, 0))]} for k, (x, y) in tops.items()]
    shared = [[(x, y) for x in range(1 + y % 2, cols - 1, 2)] for y in range(1, rows - 1)]   # the sides of two cubes each, in no word but theirs
    return {"looseClues": True, "squareLabels": names, "entries": entries, "clueGroups": lists, "offGrid": lines,
            "unclued": [{"cells": [{"x": x, "y": y} for x, y in run], "note": "Sides that two cubes share: letters of their words, and no word of their own"} for run in shared]}


def icosahedron_board(spec):
    """(the `points`, `cells` and `size` of an icosahedron's surface laid flat and its `blank` black triangles, and what is printed on it).
    A cell is its triangle without the corners, where the page's numbers stand; the triangles are drawn."""
    solid, high = nets.Icosahedron(), math.sqrt(3)
    place = lambda x, y: [round(1.5 * x, 3), round(1.5 * y * high, 3)]
    part = lambda a, b, f: tuple(p + (q - p) * f for p, q in zip(a, b, strict=True))
    cells = {at: [tuple(place(*part(one, two, f))) for one, two in zip(q, q[1:] + q[:1], strict=True) for f in (1 / 3, 2 / 3)]
             for at, q in solid.cells.items()}
    points = sorted({q for corners in cells.values() for q in corners})
    cols, rows = (max(at[k] for at in cells) + 1 for k in (0, 1))
    wide, deep = ((min(q[k] for q in points) + max(q[k] for q in points)) / 2 for k in (0, 1))
    spot = lambda x, y: [round(p - half, 3) for p, half in zip(place(x, y), (wide, deep), strict=True)]
    drawn, sides = [], sorted({tuple(sorted(side)) for q in solid.cells.values() for side in itertools.combinations(q, 2)})
    while sides:   # each line as far as it goes
        one, two = sides.pop(0)
        step = two[0] - one[0], two[1] - one[1]
        while (on := (two, (two[0] + step[0], two[1] + step[1]))) in sides:
            sides.remove(on)
            two = on[1]
        drawn.append({"points": [spot(*one), spot(*two)], "width": "thin"})
    black = {tuple(at) for at in spec["black"]}
    drawn += [{"points": [spot(*q) for q in solid.cells[at]], "closed": True, "fill": "black"} for at in sorted(black) if at in cells]
    for name, ends in POLES.items():
        drawn += [{"words": name, "at": spot(x, y + off), "size": 1.1} for (x, y), off in zip(ends, (-.4, .4), strict=True)]
        for number, at in spec[name].items():
            # the upper part of a triangle is its point or the left end of the side on top, the lower its left end or the point below
            corner = min(solid.cells[tuple(at)], key=lambda q: (q[1] if name == "X" else -q[1], q[0]))
            drawn.append({"words": number, "at": spot(*part(corner, [sum(axis) / 3 for axis in zip(*solid.cells[tuple(at)], strict=True)], .3)), "size": 0.42})
    blank = ["".join("o" if (x, y) in black else "." for x in range(cols)) for y in range(rows)]
    return {"points": [list(q) for q in points], "size": [cols, rows], "blank": blank,
            "cells": [{"at": list(at), "corners": [points.index(q) for q in corners]} for at, corners in cells.items()]}, drawn


#: The two points of the solid that each axis goes through, (x, y) on the page, the upper first.
POLES = {"X": ((6, 0), (27, 9)), "Y": ((9, 3), (24, 6))}


def icosahedron(clues, preamble, grid):
    """Two lists of words end to end, each down a spiral of triangles round its own axis: X clockwise with its numbers in the upper part of
    a triangle, Y anticlockwise with its numbers in the lower. Each number printed must stand where the counts before it put it."""
    for what, said in {"that the diagram is an icosahedron laid flat": nets.ICOSAHEDRON.pattern,
                       "which way each spiral goes": r"\bX\s*&\s*Y\s+clues\b.*\bspiral\s+paths,\s+respectively\s+clockwise\s+and\s+anti-?clockwise\b",
                       "how a spiral goes down": r"\bdropping\s+from\s+level\s+to\s+level\s+through\s+the\s+appropriate\s+bases\b",
                       "which numbers are whose": r"\bupper\s+part\s+of\s+a\s+triangle\s+to\s+the\s+X\b.*\blower\s+part\s+of\s+a\s+triangle\s+to\s+the\s+Y\b"}.items():
        if not re.search(said, preamble, re.IGNORECASE | re.DOTALL):
            raise Held(f"the preamble does not say {what}")
    spec, heads, solid = grid["icosahedron"], headings(grid, 2), nets.Icosahedron()
    black, entries, lists = {tuple(at) for at in spec["black"]}, [], []
    same_names(clues, [f"{n}{more}" for name, more in (("X", ""), ("Y", "-2")) for n in spec[name]])
    for head, name, more in zip(heads, POLES, ("", "-2"), strict=True):
        at = {number: tuple(cell) for number, cell in spec[name].items()}
        if list(at) != [str(n) for n in range(1, len(at) + 1)] or not set(at.values()) <= set(solid.cells) - black:
            raise Held(f"the {name} numbers are not 1, 2, 3 ... each in a white triangle")
        run, done = solid.spiral(at["1"], POLES[name][0], name == "X", black), 0
        for number, cell in at.items():
            text, long = worded(clues[number + more]), total(clues[number + more][1])
            if run[done:done + 1] != [cell]:
                raise Held(f"{name} {number} is printed at {cell}, and the counts before it end before {run[done:done + 1]}")
            entries.append(light(len(entries) + 1, "across", run[done:done + long], text, label=number))
            done += long
        if done != len(run) or set(run) != set(solid.cells) - black:
            raise Held(f"the {name} clues count {done} letters, and the spiral has {len(run)} of {len(solid.cells) - len(black)} triangles")
        lists.append({"heading": head, "lights": [f"{e['number']}-across" for e in entries[-len(at):]], **({"renumbered": True} if more else {})})
    return {"entries": entries, "clueGroups": lists, "drawn": icosahedron_board(spec)[1]}


def cells_of(grid, cols, rows):
    """The cells of the board a row types."""
    return set(tiles.corners({k: v for k, v in grid.items() if k not in READ_ONLY and k != "doc"}, cols, rows))


def off_count(ruled, way, count, long):
    """True if a light of `long` cells is not what its printed `count` says; `ruled`: the page's source_rows.counts_altered
    row, where its preamble says how its counts differ from its lights."""
    fits = source_rows.altered_lengths(ruled[way], [int(n) for n in re.findall(r"\d+", count)]) if ruled else {total(count)}
    return fits is not None and long not in fits


def barred(clues, preamble, grid, cols, rows, labels, pid=None):
    """An ordinary barred grid on a board of any net: each light from its printed number to the next bar, or as `lights` has it;
    beside them the lights the board's figure names itself, and `labels` ({name: "20R"}) for those entered backwards."""
    circles = grid.get("circles") or {}
    about = {name: clues[name] for names in circles.values() for name in names if name in clues}
    if len(about) != sum(map(len, circles.values())):
        raise Held("`circles` names a clue twice, or one that is not typed")
    clues = {name: clue for name, clue in clues.items() if name not in about}
    printed, ruled = {n: tuple(at) for n, at in (grid.get("numbers") or {}).items()}, source_rows.counts_altered(pid, preamble)
    own = nets.named(grid, cols, rows)
    at = {}
    for n, place in printed.items():
        if place in at:
            raise Held(f"two numbers are typed at {place}")
        at[place] = n
    found, stray = {}, []
    inside = set().union(*own.values()) if own else set()
    hub = nets.hub(grid)
    for way, cells in runs(grid, cols, rows, 2, inside | set(hub)):
        if way not in grid.get("ways", (way,)):   # `ways`: the only ways its lights go
            continue
        if cells[0] in at:
            found[f"{at[cells[0]]}-{way}"] = cells
        elif len(cells) > 2:
            stray.append(cells)
    for name, cells in (grid.get("lights") or {}).items():
        found[name] = [tuple(c) for c in cells]
        stray = [run for run in stray if not set(run) <= set(found[name])]
    bare = [u for u in grid.get("unclued") or () if not isinstance(u, str)]
    covered = {tuple(c) for u in bare for c in u}
    # a number may stand in a border of unclued cells, along which no light of its own goes
    found = {name: cells for name, cells in found.items() if name in clues or not set(cells) <= covered}
    silent = {u for u in grid.get("unclued") or () if isinstance(u, str)}
    if odd := sorted(silent - set(found) | {name for name in set(found) - set(clues) - silent if len(found[name]) > 2}
                     | {name for name in clues if name not in found and name not in own} | silent & set(clues)):
        raise Held(f"these are not one light with a clue, or one typed as unclued: {odd[:6]}")
    if missing := sorted(set(own) - set(clues)):
        raise Held(f"no clue is typed for {missing[:6]}")
    if left := [run[0] for run in stray if not set(run) <= covered]:
        raise Held(f"a light starts at {left[0]}, where no number is typed")
    entries, tails, turned, at_number = [], {}, set(), {tuple(at): n for n, at in (grid.get("numbers") or {}).items()}
    for name, said in labels.items():
        if name in found and (m := LINKED.fullmatch(said)):
            way = NAMED.fullmatch(name)[2]
            tails[name] = f"{m[3]}-{way}"
            turned |= {f"{n}-{way}" for n, back in ((m[1], m[2]), (m[3], m[4])) if back}
            if name != f"{m[1]}-{way}" or tails[name] not in found:
                raise Held(f"light {name} is labelled {said!r}, which names no two lights of the grid")
    for name in sorted(set(clues) - set(own), key=lambda n: (NAMED.fullmatch(n)[2], int(NAMED.fullmatch(n)[1])) if NAMED.fullmatch(n) else ("", 0)):
        m = NAMED.fullmatch(name)
        if not m:
            raise Held(f"clue {name!r} names no light")
        cells, count = found[name], clues[name][1]
        long = len(cells) + len(found.get(tails.get(name), ()))
        if count and off_count(ruled, m[2], source_rows.printed_count_wrong(pid, name, count) or count, long):
            raise Held(f"light {name} has {long} cells, its count is ({count})")
        said = labels.get(name) or ""
        back = name in turned or re.fullmatch(rf"{m[1]}\s*R\.?", said)
        if FROM_TO.fullmatch(said) and [at_number.get(cells[0]), at_number.get(cells[-1])] != said.split("-"):
            raise Held(f"light {name} is labelled {said!r}, and those numbers do not stand at its two ends")
        label = f"{m[1]}R" if name in turned else said if back or FROM_TO.fullmatch(said) else None
        entries.append(light(int(m[1]), m[2], cells[::-1] if back else cells, worded(clues[name]), **({"label": label} if label else {}),
                             **({"group": [name, tails[name]]} if name in tails else {})))
    last = max([e["number"] for e in entries] + [int(n) for n in printed if n.isdigit()], default=0)
    for k, (name, cells) in enumerate(own.items(), last + 1):
        if clues[name][1] and total(clues[name][1]) != len(cells):
            raise Held(f"light {name} has {len(cells)} cells, its count is ({clues[name][1]})")
        entries.append(light(k, "down", cells, worded(clues[name]), label=name))
    names = [[at.get((x, y), "") for x in range(cols)] for y in range(rows)]
    for k, (x, y) in enumerate(hub, 1):
        names[y][x] = str(k)
    quiet = [found[name] for name in found if name in silent] + [[tuple(c) for c in u] for u in bare] + ([hub] if hub else [])
    past = any(names[y][x] != str(e["number"]) and str(e["number"]) in {names[v][u] for u, v in groups.cells(e)}
               for e in entries if "label" not in e for x, y in groups.cells(e)[:1])
    lines = []
    for y, (heading, own_clues) in enumerate(circles.items()):   # its clues do not say where each word begins: one open chain
        last = max(e["number"] for e in entries) + 1
        entries.append(light(last, "across", [(x, y) for x in range(cols) if (x, y) in cells_of(grid, cols, rows)], {"lines": []}, unnumbered=True, chain="open"))
        lines += [{**({} if j else {"heading": heading}), "clue": worded(about[name])} for j, name in enumerate(own_clues)]
    groups_ = [{"heading": headings(grid, 1)[0], "lights": [f"{e['number']}-{e['direction']}" for e in entries if "chain" not in e]}] if circles and grid.get("headings") else []
    return {"squareLabels": names, "entries": entries, **({"numbersInside": True} if past else {}), **({"clueGroups": groups_} if groups_ else {}),
            **({"looseClues": True, "offGrid": lines} if lines else {}),
            **({"unclued": [{"cells": [{"x": x, "y": y} for x, y in cells]} for cells in quiet]} if quiet else {})}


def circles(clues, preamble, grid, cols, rows):
    """Digits in circles: a number along each edge from the middle, named by its corner, and one round each layer, whose start
    and way the page does not tell."""
    same_names(clues, [])
    entries = [light(k, "down", cells, {"lines": []}, label=name) for k, (name, cells) in enumerate(nets.named(grid, cols, rows).items(), 1)]
    return {"noClueList": True, "numeric": True, "entries": entries, "unclued": [
        {"cells": [{"x": x, "y": y} for x in range(grid["sides"] * y)], "note": f"Layer {y + 1}, round from any circle of it"} for y in range(1, rows)]}


def ring_of_digits(preamble, grid):
    """(the puzzle of a page that is one ring of squares and no clue, None): `starts` {"A": 1, "B": 4}, the squares, clockwise from
    the top from 1, that a letter names. The first is where the ring's one light begins, clockwise; a preamble may read it the other way too."""
    cols, starts = grid["rings"][0], grid.get("starts") or {}
    if len(grid["rings"]) != 1 or not starts or any(not 1 <= n <= cols for n in starts.values()) or len(set(starts.values())) < len(starts):
        return None, "held: a page with no clue is one ring of squares, and `starts` the letters printed in some"
    if not preamble:
        return None, "held: no preamble is typed, and nothing else says what goes in"
    name, first = next(iter(starts.items()))
    names = [""] * cols
    for letter, n in starts.items():
        names[n - 1] = letter
    cells = [((first - 1 + i) % cols, 0) for i in range(cols)]
    return {"dimensions": {"cols": cols, "rows": 1}, "lightPaths": "line", "noClueList": True, "numeric": True, "preamble": preamble,
            "board": {"shape": "round", **{k: grid[k] for k in ("sides", "centre") if k in grid}}, "squareLabels": [names],
            "entries": [light(1, "across", cells, {"lines": []}, label=name)]}, None


FORMS = {"pentagon": pentagons, "diamonds": diamonds, "isometric": isometric, "circles": circles}


def takes(grid):
    """Whether a reading of a `tiles` board is filed here, its lights being the board's or its numbers', and not a square grid's."""
    return grid.get("net") in {"diamonds", "isometric", "circles", "shield", "dome"} or bool({"headings", "numbers", "lights", "embedded", "triangles", "rounds", "dodecahedron", "boxes", "cubes", "icosahedron", *REELS, *FIGURES} & set(grid))


#: The one net of a dodecahedron the page prints, as (face, the way its next lies, next): 2 hangs under 1, 2 to 6 stand in a row with their
#: points down, and 11 to 7 under and between them with theirs up, 12 under 11. A way is the angle of the side between, clockwise from the right.
STRIP = [(1, 90, 2), (2, 126, 11), (2, 54, 10), (10, -54, 3), (3, 54, 9), (9, -54, 4), (4, 54, 8), (8, -54, 5), (5, 54, 7), (7, -54, 6), (11, 90, 12)]
#: How long a face's side is, and how far out from the middle its centre cell goes, as a part of the whole.
FACE_SIDE, HUB = 2.6, 0.42


def dodecahedron_board(ways):
    """(the `points` and `cells` of a dodecahedron's net, its size, the pairs of cells that meet once it is folded, the arrows drawn in
    it). Face n is row n - 1: five cells along its sides, clockwise from the top left, and the one in the middle last."""
    import cube
    import drawn_art
    round_, flat = FACE_SIDE / 2 / math.sin(math.pi / 5), FACE_SIDE / math.tan(math.pi / 5)
    turn = lambda angle, far, of=(0, 0): (of[0] + far * math.cos(math.radians(angle)), of[1] + far * math.sin(math.radians(angle)))
    middle, first, folds = {1: (0, 0)}, {1: -54}, []
    for face, way, after in STRIP:
        middle[after], first[after] = turn(way, flat, middle[face]), -90 if first[face] == -54 else -54
        folds.append((face, way, after))
    # the sides of a face, each by the angle it lies at, from the one that `clockwise` puts first
    sides = {n: sorted((first[n] + 72 * k for k in range(5)), key=lambda angle: (angle + 135) % 360) for n in middle}
    nth = lambda n, angle: next(k for k, side in enumerate(sides[n]) if not round(side - angle) % 360)
    left, top = (min(turn(side - 36, round_, middle[n])[k] for n in middle for side in sides[n]) for k in (0, 1))
    points, cells, drawn = [], [], []

    def point(q):
        q = [round(q[0] - left, 3), round(q[1] - top, 3)]
        near = next((k for k, p in enumerate(points) if math.dist(p, q) < 0.01), None)
        if near is None:
            points.append(q)
        return len(points) - 1 if near is None else near
    for n in sorted(middle):
        rim, hub = ([point(turn(side - 36, far, middle[n])) for side in sides[n]] for far in (round_, round_ * HUB))
        cells += [{"at": [k, n - 1], "corners": [rim[k], rim[(k + 1) % 5], hub[(k + 1) % 5], hub[k]]} for k in range(5)]
        cells.append({"at": [5, n - 1], "corners": hub})
        arc = [turn(angle, round_ * HUB * 0.7, middle[n]) for angle in range(150, 29, -15)]
        drawn.append({"points": [[x - left, y - top] for x, y in (arc if ways.get(str(n)) == "anticlockwise" else arc[::-1])], "arrow": True, "width": "thin"})
    wide, deep = ((min(q[k] for q in points) + max(q[k] for q in points)) / 2 for k in (0, 1))
    for shape in drawn:
        off = (0, 0) if drawn_art.is_plain(shape) else (wide, deep)
        shape["points"] = [[round(x - off[0], 3), round(y - off[1], 3)] for x, y in shape["points"]]
    met = cube.solid_meetings({n: 5 for n in middle}, [((a, nth(a, way)), (b, nth(b, way + 180))) for a, way, b in folds])
    return {"points": points, "cells": cells, "size": [6, 12]}, [[[j, a - 1], [k, b - 1]] for (a, j), (b, k) in met], drawn


def dodecahedron(clues, preamble, grid):
    """A word of five round each face, the way of its arrow and from a cell nobody tells, clued by a letter in no order; the numbered
    clues are for those letters, mixed, and the one in the middle."""
    ways, names = grid["dodecahedron"]["ways"], [str(n) for n in range(1, 13)]
    if list(ways) != names or not set(ways.values()) <= {"clockwise", "anticlockwise"}:
        raise Held("`ways` is the way of the arrow in each face, 1 to 12")
    for what, said in {"which clues are of group A and which of B": r"\bgroup\s+A\b.*\bsix\s+letters\b.*\bfive-letter\s+word\b.*\bgroup\s+B\b",
                       "that the arrows show the way round": r"\binscribed\s+round\b.*\bdirections?\s+shown\s+by\s+the\s+arrows\b",
                       "that the middle letters spell words": r"\bcentral\s+letters\s+spell\b"}.items():
        if not re.search(said, preamble, re.IGNORECASE | re.DOTALL):
            raise Held(f"the preamble does not say {what}")
    letters = [name for name in clues if name not in names]
    if [name for name in clues if name in names] != names or len(letters) != 12 or any(not re.fullmatch("[a-z]", name) for name in letters):
        raise Held("the page's clues are not 1 to 12 and twelve letters")
    _, met, drawn = dodecahedron_board(ways)
    entries = [light(n, "across", [(k, n - 1) for k in range(5)], {"lines": []}, label=str(n)) for n in range(1, 13)]
    lights = [f"{n}-across" for n in range(1, 13)]
    lines = [{**({"heading": "Group A"} if name == "1" else {}), "label": name, "clue": worded(clues[name]),
              "cells": [{"x": x, "y": int(name) - 1} for x in range(6)], "jumbled": True} for name in names]
    lines += [{**({"heading": "Group B"} if name == letters[0] else {}), "label": name, "clue": worded(clues[name]), "among": lights} for name in letters]
    rule = {"squares": "light", "way": "clockwise"}
    if back := [f"{n}-across" for n in names if ways[n] == "anticlockwise"]:
        rule["anticlockwise"] = back
    return {"startHidden": rule, "looseClues": True, "edgesMatch": met, "entries": entries, "offGrid": lines, "drawn": drawn,
            "squareLabels": [[""] * 5 + [name] for name in names],
            "unclued": [{"cells": [{"x": 5, "y": y} for y in range(12)], "note": "The central letters, in the order of the numbers"}]}


def triangle_board(spec):
    """(the `points` and `cells` of a triangle of side `side` cut into triangles, less those numbered in `less`, its size, the
    three or six cells of each triangle clockwise, and what is drawn over them). A letter mirrored across a side is one cell
    that lies on both its triangles, so the side is drawn over the cell, broken where the letters stand. Triangles are numbered
    row by row from the top; a vertex (j, i) is the i-th along the level line j."""
    import drawn_art
    n, two = spec["side"], spec.get("letters", 1) == 2
    long = 4.5 if two else 3
    high = long * math.sqrt(3) / 2
    triangles = {}
    for r in range(1, n + 1):
        for m in range(1, 2 * r):
            k = (m - 1) // 2
            triangles[(r - 1) ** 2 + m] = ([(r - 1, k), (r, k + 1), (r, k)] if m % 2 else
                                            [(r - 1, k), (r - 1, k + 1), (r, k + 1)])
    triangles = {t: v for t, v in triangles.items() if t not in spec.get("less", ())}
    spot = lambda j, i: (((n - j) / 2 + i) * long, j * high)
    left, top = (min(spot(*v)[k] for corners in triangles.values() for v in corners) for k in (0, 1))
    move = lambda q: (round(q[0] - left, 3), round(q[1] - top, 3))
    mean = lambda *qs: tuple(sum(axis) / len(qs) for axis in zip(*qs, strict=True))
    part = lambda a, b, f: (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
    middle = {t: mean(*(spot(*v) for v in corners)) for t, corners in triangles.items()}
    sides = {}
    for t, corners in triangles.items():
        for a, b in zip(corners, corners[1:] + corners[:1], strict=True):
            sides.setdefault(frozenset((a, b)), []).append(t)
    held, drawn = [], []
    groups_of = {t: g for g, group in enumerate(spec.get("groups") or ()) for t in group}
    for side, of in sides.items():
        a, b = (spot(*v) for v in sorted(side))
        across = [middle[t] for t in of]
        if two:
            half = across if len(of) == 2 else [*across, mean(a, b)]
            held += [(of, [a, *half]), (of, [b, *half])]
        else:
            # The cell stops short of the corners, which leaves the page's print room there.
            short = [[part(c, corner, .55) for c in across] for corner in (a, b)]
            ends = [] if len(of) == 2 else [part(a, b, .225), part(b, a, .225)]
            held.append((of, [*across, *short[0], *short[1], *ends]))
        if len(of) == 1:
            drawn.append({"points": [list(move(a)), list(move(b))]})
        else:
            thick = groups_of.get(of[0]) != groups_of.get(of[1])
            for f, g in ((0, .22), (.45, .55), (.78, 1)) if two else ((0, .3), (.7, 1)):
                drawn.append({"points": [list(move(part(a, b, f))), list(move(part(a, b, g)))], **({} if thick else {"width": "thin"})})
    clockwise = []
    for of, points in held:
        u, v = mean(*points)
        clockwise.append((of, sorted((move(q) for q in points), key=lambda q: math.atan2(q[1] - move((u, v))[1], q[0] - move((u, v))[0]))))
    mids = [mean(*points) for _, points in clockwise]
    rows = sorted({round(y, 1) for _, y in mids})
    at, cols = {}, 0
    for row, y in enumerate(rows):
        along = sorted((c for c, q in enumerate(mids) if round(q[1], 1) == y), key=lambda c: mids[c][0])
        at.update({c: (x, row) for x, c in enumerate(along)})
        cols = max(cols, len(along))
    points = sorted({q for _, corners in clockwise for q in corners})
    cells = [{"at": list(at[c]), "corners": [points.index(q) for q in corners]} for c, (_, corners) in enumerate(clockwise)]
    rule = {ring_lights.LAID: {at[c]: mids[c] for c in at}}
    lights = {t: ring_lights.clockwise([at[c] for c, (of, _) in enumerate(clockwise) if t in of], rule) for t in triangles}
    if spec.get("at"):
        for t, corners in triangles.items():
            # the print stands in the middle, or by the bottom left corner of an upright triangle and the foot of the others
            to = part(spot(*corners[2]), middle[t], .3) if spec["at"] == "corner" else middle[t]
            drawn.append({"words": str(t), "at": list(move(to)), "size": 0.35})
    drawn += [{"words": word, "at": list(move((x * long, j * high))), "size": 0.5} for word, x, j in spec.get("words") or ()]
    # a plain line on a `tiles` board is in the net's units; anything else is measured from the middle of the board
    wide, deep = ((min(q[k] for q in points) + max(q[k] for q in points)) / 2 for k in (0, 1))
    for shape in drawn:
        if not drawn_art.is_plain(shape):
            for q in shape.get("points") or [shape["at"]]:
                q[0], q[1] = round(q[0] - wide, 3), round(q[1] - deep, 3)
    return {"points": [list(q) for q in points], "cells": cells, "size": [cols, len(rows)]}, lights, drawn


def triangles(clues, preamble, grid, labels):
    """A light round each triangle (triangle_board). `clued` says how the lines go to them: "own", a line is numbered as its
    triangle is and the rest have none; "heads", a line is headed by the numbers of the two triangles its answer is halved
    between, and is known by the first; "any", each line's answer goes round one triangle the page does not say."""
    spec = grid["triangles"]
    board, lights, drawn = triangle_board(spec)
    clued, heads = spec["clued"], spec.get("heads") or {}
    lines = []
    if clued == "any":
        entries, ids = loose({t: ("across", cells, {}) for t, cells in lights.items()}, 0)
        among = sorted(ids.values(), key=lambda i: int(i.split("-")[0]))
        lines = [{**({"heading": heads[k]} if k in heads else {}), "label": k, "clue": worded(clue), "among": among}
                 for k, clue in clues.items()]
    elif clued == "own":
        same_names(set(clues) | {str(t) for t in lights}, [str(t) for t in lights])
        entries = [light(t, "across", cells, worded(clues[str(t)]) if str(t) in clues else {"missing": True})
                   for t, cells in lights.items()]
    elif clued == "heads":
        named = []
        for k, clue in clues.items():
            of = [int(t) for t in re.findall(r"\d+", labels.get(k) or "")]
            if len(of) != 2 or str(of[0]) != k or not set(of) <= set(lights):
                raise Held(f"clue {k} is not headed by the numbers of two triangles, its own first: {labels.get(k)!r}")
            named.append(of)
        taken = Counter(t for of in named for t in of)
        for (k, clue), of in zip(clues.items(), named, strict=True):
            shared = [f"{t}-across" for t in of if taken[t] > 1]
            lines.append({"label": labels[k], "clue": worded(clue), "lights": [[f"{t}-across" for t in of]],
                          **({"shared": shared} if shared else {})})
        if bare := sorted(set(lights) - set(taken)):
            raise Held(f"no clue is headed by the triangles {bare[:5]}")
        entries = [light(t, "across", cells, {"lines": [n for n, of in enumerate(named, 1) if t in of]})
                   for t, cells in lights.items()]
    else:
        raise Held(f"`clued` is own, heads or any, not {clued!r}")
    return {"startHidden": round_rule(preamble), "entries": entries, "drawn": drawn,
            **({"offGrid": lines, "looseClues": True} if lines else {})}


def tiled_puzzle(typed, grid, pid=None):
    """(the attributes and entries of the page, None), or (None, why it is held). `typed` {reader: {"clues", "labels", "preamble"}}; `pid`: the page's id, for its source rows."""
    import figure_pages   # which imports this module
    import file_typed_pages   # which imports typed_boards, which imports this module
    if "globe" in grid:
        typed = {name: figure_pages.globe_typing(t) for name, t in typed.items()}
    if "cards" in grid:
        typed = {name: figure_pages.cards_typing(t) for name, t in typed.items()}
    if "lettered" in grid:
        typed = {name: figure_pages.lettered_typing(t) for name, t in typed.items()}
    if "flower" in grid:
        typed = {name: figure_pages.flower_typing(t) for name, t in typed.items()}
    said = {name: without_headings(t["preamble"], grid.get("rounds") or grid.get("headings") or ()) for name, t in typed.items() if t.get("preamble")}
    preamble = grid.get("preamble") or file_typed_pages.preamble_of(None, said)[0]
    if not preamble:
        return None, "held: the typed preambles do not agree, or none is typed"
    lists = [list(t["clues"]) for t in typed.values()]
    if any(set(names) != set(lists[0]) for names in lists):
        return None, "held: the readers name different clues"
    keys = {k: f"{i}-across" for i, k in enumerate(lists[0], 1)}   # settled() keys a light by number and direction
    clues, _, _, lines = file_typed_pages.settled({name: {keys[k]: (c.get("clue") or "", c.get("enum")) for k, c in t["clues"].items()}
                                                   for name, t in typed.items()}) if keys else ({}, None, None, [])
    if lines:
        return None, "held: the readers differ on clues: " + " / ".join(lines)
    clues = {k: clues[at] for k, at in keys.items()}
    if blank := [k for k, (text, _) in clues.items() if not text]:
        return None, f"held: clue {blank[0]} has no words"
    labels, *others = [{k: v for k, v in (t.get("labels") or {}).items() if v} for t in typed.values()]
    if "rounds" not in grid and any(o != labels for o in others):
        return None, "held: the readers differ on the clues' labels"
    made = triangle_board(grid["triangles"])[0] if "triangles" in grid else {}
    if "dodecahedron" in grid:
        made = dodecahedron_board((grid["dodecahedron"] or {}).get("ways") or {})[0]
    if "icosahedron" in grid:
        made = icosahedron_board(grid["icosahedron"])[0]
    try:
        reel = reel_board(grid)
        figure = figure_pages.board_of(grid)
    except Held as why:
        return None, f"held: {why}"
    grid = {**grid, **made, **({**reel["board"], "size": reel["size"]} if reel else {}), **({**figure[1], "size": figure[2]} if figure else {})}
    size = grid.get("size") or (SIZED[grid["net"]](grid) if grid.get("net") in SIZED else None)
    if not size:
        return None, "held: the row does not say the `size` of its grid, [columns, rows]"
    cols, rows = size
    board = {k: v for k, v in grid.items() if k not in READ_ONLY | {"doc", "size"}}
    try:
        if missing := [k for k in tiles.KEYS[board.get("net") or ("curves" if "curves" in board else "")][0] if k not in board]:
            raise Held(f"the board does not say its {missing[0]}")
        if why := tiles.size_fault(board, cols, rows):
            raise Held(why)
        if "triangles" in grid:
            body = triangles(clues, preamble, grid, labels)
        elif "dodecahedron" in grid:
            body = dodecahedron(clues, preamble, grid)
        elif figure:
            heads = [{k: c.get("heading") or "" for k, c in t["clues"].items()} for t in typed.values()]
            if any(said != heads[0] for said in heads):
                raise Held("the readers differ on the clues' headings")
            body = figure_pages.filed(figure, clues, preamble, grid, labels, heads[0])
        elif reel:
            body = reels(clues, preamble, grid, reel)
        elif "boxes" in grid:
            body = boxes(clues, preamble, grid, cols, rows)
        elif "cubes" in grid:
            body = cubes(clues, preamble, grid, cols, rows, labels)
        elif "icosahedron" in grid:
            body = icosahedron(clues, preamble, grid)
        elif "rounds" in grid:
            body = rounds(clues, preamble, grid, cols, rows, [labels, *others])
        else:
            form = embedded if grid.get("embedded") else FORMS.get(grid.get("net"))
            body = form(clues, preamble, grid, cols, rows) if form else barred(clues, preamble, grid, cols, rows, labels, pid)
    except Held as why:
        return None, f"held: {why}"
    body = {"dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line", "board": board,
            "squareLabels": [[""] * cols for _ in range(rows)], **body, "preamble": preamble,
            **{k: grid[k] for k in ("blank", "marked") if k in grid}}
    lit = {at for e in body["entries"] for at in groups.cells(e)} | {(c["x"], c["y"]) for u in body.get("unclued") or () for c in u["cells"]}
    if figure or "rounds" in grid:   # a numbered square holds its number alone
        lit |= {(x, y) for y, row in enumerate(body["squareLabels"]) for x, label in enumerate(row) if label}
    dark = {(x, y) for y, row in enumerate(grid.get("blank") or ()) for x, ch in enumerate(row) if ch == "o"}
    if bare := sorted(set(tiles.corners(board, cols, rows)) - lit - dark, key=lambda at: at[::-1]):
        return None, f"held: no light has the cells {bare[:5]}"
    why = tiles.faults(body)
    return (None, f"held: {why[0]}") if why else (body, None)
