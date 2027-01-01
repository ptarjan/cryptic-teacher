"""Files a typed page whose board of shaped cells says itself where its lights are, for tools/typed_boards.py: two readers type
its clues whole (--boards DIR/<reader>/listener-<n>.json) and its board as two alike rows of listener_boards_eye.tsv.

The row is the puzzle's `board` (docs/PUZZLE_FORMAT.md) with, where the page has them, what is not the board's own (READ_ONLY):
`headings`, over its clue lists in their order; `numbers`, {"12": [x, y]}, where each is printed; `blank`, as in the puzzle
file; `marked`, the same; `lights`, {"12-across": [[x, y], ...]}, a light that does not run as `runs` has it; and `unclued`, the
lights with no clue, each by its name or its cells. `noClueList` is a page of a diagram and a preamble alone. `embedded` is a
`crossed` page whose numbered squares each have their word in the square and the four hexagons about it.

A clue is typed under its own name, with "-2" or "-3" after it in the second or the third list that has that name."""
import re

import groups
import nets
import tiles

READ_ONLY = {"headings", "numbers", "blank", "marked", "lights", "unclued", "noClueList", "embedded"}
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
    square, which one the solver finds, and the rest clockwise round it (`startHidden`), as the preamble must say."""
    import ring_lights
    if not re.search(r"\bwritten\s+clockwise\b", preamble, re.IGNORECASE):
        raise Held("the preamble does not say the letters are written clockwise")
    wide, deep = cols // 2, rows // 2
    same_names(clues, [str(n) for n in range(1, wide * deep + 1)])
    rule = {"squares": "compass", "centre": "any", "way": "clockwise"}
    entries, labels = [], [[""] * cols for _ in range(rows)]
    for n in range(1, wide * deep + 1):
        j, i = divmod(n - 1, wide)
        x, y = 2 * i + 1, 2 * j + 1
        labels[y][x] = str(n)
        entries.append(light(n, "across", ring_lights.ring(x, y, rule), worded(clues[str(n)])))
    return {"startHidden": rule, "squareLabels": labels, "entries": entries}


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


def barred(clues, preamble, grid, cols, rows, labels):
    """An ordinary barred grid on a board of any net: each light from its printed number to the next bar, or as `lights` has it;
    beside them the lights the board's figure names itself, and `labels` ({name: "20R"}) for those entered backwards."""
    printed = {n: tuple(at) for n, at in (grid.get("numbers") or {}).items()}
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
        if count and total(count) != long:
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
    return {"squareLabels": names, "entries": entries,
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
    return grid.get("net") in {"diamonds", "isometric", "circles", "shield", "dome"} or bool({"headings", "numbers", "lights", "embedded"} & set(grid))


def tiled_puzzle(typed, grid):
    """(the attributes and entries of the page, None), or (None, why it is held). `typed` {reader: {"clues", "labels", "preamble"}}."""
    import file_typed_pages   # which imports typed_boards, which imports this module
    said = {name: t["preamble"] for name, t in typed.items() if t.get("preamble")}
    preamble, _ = file_typed_pages.preamble_of(None, said)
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
    if any(o != labels for o in others):
        return None, "held: the readers differ on the clues' labels"
    size = grid.get("size") or (SIZED[grid["net"]](grid) if grid.get("net") in SIZED else None)
    if not size:
        return None, "held: the row does not say the `size` of its grid, [columns, rows]"
    cols, rows = size
    board = {k: v for k, v in grid.items() if k not in READ_ONLY | {"doc", "size"}}
    try:
        if missing := [k for k in tiles.KEYS[board.get("net", "")][0] if k not in board]:
            raise Held(f"the board does not say its {missing[0]}")
        if why := tiles.size_fault(board, cols, rows):
            raise Held(why)
        form = embedded if grid.get("embedded") else FORMS.get(grid.get("net"))
        body = form(clues, preamble, grid, cols, rows) if form else barred(clues, preamble, grid, cols, rows, labels)
    except Held as why:
        return None, f"held: {why}"
    body = {"dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line", "board": board,
            "squareLabels": [[""] * cols for _ in range(rows)], **body, "preamble": preamble,
            **{k: grid[k] for k in ("blank", "marked") if k in grid}}
    lit = {at for e in body["entries"] for at in groups.cells(e)} | {(c["x"], c["y"]) for u in body.get("unclued") or () for c in u["cells"]}
    dark = {(x, y) for y, row in enumerate(grid.get("blank") or ()) for x, ch in enumerate(row) if ch == "o"}
    if bare := sorted(set(tiles.corners(board, cols, rows)) - lit - dark, key=lambda at: at[::-1]):
        return None, f"held: no light has the cells {bare[:5]}"
    why = tiles.faults(body)
    return (None, f"held: {why[0]}") if why else (body, None)
