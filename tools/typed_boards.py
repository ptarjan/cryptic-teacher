"""Typed pages whose grid is no rectangle of squares, or whose answers go round their numbers: what two readers typed
of such a page, as the keys of its puzzle (docs/PUZZLE_FORMAT.md `board`, `startHidden`). tools/file_typed_pages.py
files them."""
import collections
import itertools
import json
import math
import re
from pathlib import Path

import drawn_art
import enumeration
import ring_lights as number_rings
import tiled_pages
import tiles
import unclued_counts

#: A preamble whose answers go round their numbers (`startHidden`): about each number, in the block of nine it is the
#: middle of, or in the squares it is printed in.
ROUND_NUMBER = re.compile(r"\b(?:a?round|surround(?:s|ing|ed)?|compass)\b", re.IGNORECASE)
IN_BLOCK = re.compile(r"\bcent(?:re|ral)\s+square\s+of\s+a\s+block\s+of\s+nine\b", re.IGNORECASE)
LIKE_NUMBERED = re.compile(r"\blike-numbered\s+squares\b", re.IGNORECASE)
_LONG = "four five six seven eight nine ten eleven twelve".split()
#: A length a preamble gives its answers ("nine letters", "seven- or nine-letter words"), or the open squares of a ring.
ANSWER_LONG = re.compile(rf"\b({'|'.join(_LONG)}|[4-9]|1\d)\b(?:(?=(?:[\s,-]|\b(?:or|and|to|{'|'.join(_LONG)}|\d+)\b)*letter)"
                         r"|(?=\s+(?:blank|squares)\b))", re.IGNORECASE)
#: Where a nine-letter answer has its number's own square; and an answer that goes by steps, not round.
CENTRE_FIRST = re.compile(r"\bfirst\s+letter\s+in\s+the\s+numbered\s+square\b", re.IGNORECASE)
BY_STEPS = re.compile(r"\b(?:vertically\s+or\s+horizontally|horizontally\s+or\s+vertically)[\s,]+but\s+not\s+diagonally\b", re.IGNORECASE)
#: The surrounding letters in no order the page gives, and the quotation round its edge that helps to place them (Listener 3487);
#: its middle squares hold letters no two alike.
FROM_BAR = re.compile(r"\bperimeter\s+contains\s+a\s+quotation\b[^.]*\bstarting\s+from\s+the\s+bar\s+on\s+the\s+top\s+line\s+and\s+running\s+clockwise\b", re.IGNORECASE)
MIDDLES = re.compile(r"\bcentral\s+squares\s+each\s+contain\s+a\s+different\s+letter\b", re.IGNORECASE)
#: A page that prints no number: each word goes about a square with a thick line on all four sides (Listener 3642).
ISOLATED = re.compile(r"\bisolated\s+(?:box|square)\s+at\s+the\s+centre\s+of\s+a\s+3\s*(?:by|x|\u00d7)\s*3\s+square\b", re.IGNORECASE)
ANY_ORDER = re.compile(r"\bin\s+any\s+(?:way|order)\s+(?:a?round|surrounding)\b", re.IGNORECASE)
#: Two four-letter answers in the eight squares, one read each way (Listener 3201).
PAIRED = re.compile(r"\bpair\s+of\s+four-letter\s+answers\b[^.]*\bback\s+to\s+back\b", re.IGNORECASE)
#: Each light goes round the thick line its number stands beside, not round its number (Listener 2565); and the quotation
#: round the whole grid that such a page may say nothing else of.
ROUND_LINE = re.compile(r"\bsquares\s+surrounding\s+the\s+(?:heavy|thick)\s+line\s+with\s+the\s+corresponding\s+number\b", re.IGNORECASE)
PERIMETER = re.compile(r"\bsquares\s+round\s+the\s+perimeter\s+of\s+the\s+(?:diagram|grid)\s+(?:will\s+)?contain\s+a\s+quotation\b", re.IGNORECASE)
#: A word of five in the square of its number and the four beside it, its letters placed by those over the thick lines (Listener 1329).
BESIDE = re.compile(r"\beach\s+letter\s+must\s+be\s+fitted\s+into\s+a\s+square\s+of\s+its\s+cross\s+so\s+that\s+the\s+letters\s+bordering\s+it\s+on\s+the"
                    r"\s+other\s+side\s+of\s+a\s+thick\s+line\s+are\s+all\s+adjacent\s+to\s+it\s+in\s+the\s+alphabet\b", re.IGNORECASE)
#: Words of seven and nine letters entered as eight (Listener 2807).
DOUBLE_OR_QUIT = re.compile(r"\bseven-letter\s+words\s+the\s+middle\s+letter\s+must\s+double,\s+for\s+nine-letter\s+ones\s+it\s+must\s+quit\b", re.IGNORECASE)
CLOCKWISE = re.compile(r"(?<!anti)(?<!anti-)(?<!counter)(?<!counter-)\bclockwise\b", re.IGNORECASE)
EITHER_WAY = re.compile(r"\b(?:anti|counter)-?\s?clockwise\b|\beither\s+(?:direction|way)\b", re.IGNORECASE)


def isolated(rows):
    """The squares of `rows` (`bars`) with a thick line on all four sides, in reading order."""
    return [(x, y) for y in range(1, len(rows)) for x in range(1, len(rows[y])) if rows[y][x] == "+" and rows[y][x - 1] in "r+" and rows[y - 1][x] in "b+"]


def ring_rule(rows, numbers, preamble):
    """(the `startHidden` rule of a page, None) read from its preamble and its grid (tools/ring_lights.py), or (None, why it
    is held); (None, None) for a page whose answers do not go round their numbers."""
    import ring_lights
    text, rule = preamble or "", {}
    said = {_LONG.index(n) + 4 if (n := m[1].lower()) in _LONG else int(n): m[1] for m in ANSWER_LONG.finditer(text)}
    block = IN_BLOCK.search(text)
    white = {(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch != "#"}
    if ROUND_LINE.search(text):
        return {"squares": "light"}, None
    if ISOLATED.search(text):
        if numbers or not isolated(rows):
            return None, "held: the preamble speaks of isolated boxes, and the grid has numbers or no square barred on all four sides"
        return {"squares": "light", "centre": "any"}, None
    if BESIDE.search(text):
        return {"squares": "compass", "centre": "any", "way": "any", "beside": "alphabet"}, None
    if DOUBLE_OR_QUIT.search(text):
        said.pop(7, None)
        said.pop(9, None)
    if len(set(numbers.values())) < len(numbers):
        if not LIKE_NUMBERED.search(text):
            return None, None
        rule["squares"] = "printed"
        size = len(numbers) // len(set(numbers.values()))
    elif not (block or ROUND_NUMBER.search(text)):
        return None, None
    elif not any((c + x, r + y) in white for r, c in numbers for x in (-1, 1) for y in (-1, 1)):
        rule["squares"] = "compass"
        size = 4
    elif PAIRED.search(text):
        rule["pair"] = True
        size = 8
        said.pop(4, None)
    elif not (block or 8 in said or 9 in said):
        return None, None
    else:
        size = 8
        if block or 9 in said and 8 not in said:
            rule["centre"] = "first" if CENTRE_FIRST.search(text) else "any"
            size = 9
    if other := [word for n, word in said.items() if n != size]:
        return None, f"held: the preamble gives answers of {other[0]} letters, and a light round its number has {size}"
    if ANY_ORDER.search(text):
        if size != 9 or rule.get("centre") != "any":
            return None, "held: the preamble puts the letters round the number in any order, and no letter of nine in its own square"
        rule["way"] = "any"
    elif BY_STEPS.search(text):
        rule["way"] = "steps"
    elif not EITHER_WAY.search(text) and any(
            CLOCKWISE.search(part) and re.search(r"\b(?:round|around|compass|inserted|entered)\b", part, re.IGNORECASE)
            for part in re.split(r"[.;]\s", text)):
        rule["way"] = "clockwise"
    # How many go each way, and what the letters of some squares make in some order, by the preamble: a fill is held to both.
    if "way" not in rule and "pair" not in rule and ring_lights.EQUAL_WAYS.search(text):
        rule["equalWays"] = True
    edges = {(x, y) for x, y in white if x in (0, len(rows[0]) - 1) or y in (0, len(rows) - 1)}
    rule.update(ring_lights.said(text, {"sidesSpell": len(edges), **({"numbersSpell": len(numbers)} if "centre" in rule else {})}))
    return rule or True, None


def joined_rings(rows, numbers, lines, preamble):
    """(the keys of the puzzle, None) of a page with two clues to each printed number, whose answers run together round it less the
    letters `ring_lights.JOIN_LOSES` leaves out (Listener 3628), or (None, why it is held). `lines`: its clue lines, a number's
    first labelled by the number and its second by that and "-2"."""
    import ring_lights
    said = {line.get("label"): line["clue"] for line in lines}
    names = [name for n in sorted(numbers.values()) for name in (str(n), f"{n}-2")]
    if [line.get("label") for line in lines] != names or len(set(names)) < len(names):
        return None, "held: the clues are not two for each printed number, in order"
    if not all(len(enumeration.counts(c.get("enumeration") or "")) == 1 for c in said.values()):
        return None, "held: a clue prints no count, or one of several words"
    body, why = ring_puzzle(rows, numbers, {n: (said[str(n)]["text"], None) for n in numbers.values()}, {"jumbled": []}, preamble)
    if why:
        return None, why
    for e in body["entries"]:
        first, second = said[str(e["number"])], said[f"{e['number']}-2"]
        if sum(enumeration.counts(first["enumeration"]) + enumeration.counts(second["enumeration"])) < e["length"] + 4:
            return None, f"held: the answers at {e['number']} are too short to lose two letters each and leave {e['length']}"
        e.update(clue=dict(first), alsoClued=[dict(second)], joinLoses=2)
    even = [f"{e['number']}-across" for e in body["entries"] if e["number"] % 2 == 0] if ring_lights.EVEN_JUMBLED.search(preamble) else []
    return {**body, "startHidden": {"jumbled": even} if even else True}, None


def ring_puzzle(rows, numbers, clues, rule, preamble=None):
    """(the keys of a `startHidden` puzzle, None) of a page whose clues, {printed number: (text, count)}, are each
    answered round their number by `rule` (ring_rule), or (None, why it is held). No clue at all makes each light one
    that a line of `looseClues` answers. A quotation that `preamble` says is round the whole grid is an `unclued` light."""
    import file_typed_pages   # both import this module
    import ring_lights
    told = {} if rule is True else rule
    boxes = isolated(rows) if told.get("squares") == "light" and "centre" in told else ()
    if boxes and (numbers or clues):
        return None, "held: a page of isolated boxes prints no number, and its clues name none"
    printed = numbers
    if boxes:   # the lights count by their first squares, as on any page with no number
        numbers = {(y, x): n for n, (x, y) in enumerate(boxes, 1)}
    if not numbers or clues and set(numbers.values()) != set(clues):
        return None, "held: the clues are not one for each printed number"
    at = collections.defaultdict(list)
    for (r, c), n in sorted(numbers.items()):
        at[n].append((c, r))
    white = {(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch != "#"}
    if told.get("squares") not in ("printed", "light") and "centre" not in told:
        white -= {(c, r) for r, c in numbers}
    entries, covered = [], set()
    for n, places in sorted(at.items()):
        squares = (ring_lights.ring(*places[0], told) if boxes else ring_lights.round_line(rows, *places[0]) if told.get("squares") == "light" else ring_lights.printed_ring(places, told))
        if not squares:
            return None, f"held: {n} is not beside one thick line alone"
        text, count = clues.get(n, (None, None))
        if not set(squares) <= white:
            return None, f"held: the {len(squares)} squares round {n} are not all open"
        if count and sum(enumeration.counts(count)) not in (0, len(squares)):
            return None, f"held: the count of {n} is ({count}), not {len(squares)} letters"
        covered.update(squares)
        entries.append({"number": n, "direction": "across", "position": {"x": squares[0][0], "y": squares[0][1]},
                        "length": len(squares), "cells": [{"x": x, "y": y} for x, y in squares],
                        "clue": {"text": text, **({"enumeration": count} if count else {})} if clues else {"lines": []},
                        "solution": None})
    if told.get("squares") != "light" and len({e["length"] for e in entries}) > 1:
        return None, "held: the numbers are not each printed in as many squares"
    if missed := sorted(white - covered):
        return None, f"held: no light goes through the squares {missed}"
    bars = [row.replace("#", ".") for row in rows]
    if "beside" in told:
        for e in entries:
            e["uncrossed"] = True   # no two crosses share a square
    edge = [(x, y) for y in range(len(rows)) for x in range(len(rows[0])) if x in (0, len(rows[0]) - 1) or y in (0, len(rows) - 1)]
    round_all = [{"cells": [{"x": x, "y": y} for x, y in ring_lights.clockwise(edge)],
                  "note": "The perimeter, clockwise from the top left: a quotation that may begin anywhere and run either way"}] if PERIMETER.search(preamble or "") else []
    if FROM_BAR.search(preamble or ""):
        starts = [x + 1 for x, ch in enumerate(rows[0][:-1]) if ch in "r+" and (0, x) not in numbers]
        if len(starts) != 1:
            return None, f"held: the preamble starts a quotation from the bar on the top line, and {len(starts)} are there"
        clockwise = ring_lights.clockwise(edge)
        begin = clockwise.index((starts[0], 0))
        round_all.append({"cells": [{"x": x, "y": y} for x, y in clockwise[begin:] + clockwise[:begin]],
                          "note": "The perimeter, clockwise from the bar on the top line: a quotation"})
    if told.get("way") == "any" and MIDDLES.search(preamble or ""):
        round_all.append({"cells": [{"x": c, "y": r} for r, c in sorted(numbers)],
                          "note": "The numbered squares, row by row: letters no two alike"})
    return {"lightPaths": "line", "startHidden": rule, **({"unclued": round_all} if round_all else {}), **({"bars": bars} if any(set(row) - {"."} for row in bars) else {}), **({"noNumbers": True} if boxes else {"squareLabels": file_typed_pages.print_labels(rows, printed)}), "entries": entries}, None


#: The round grid a page prints, read off its picture: a row a reading, two a page, which must agree. `grid` is JSON:
#: `rings` counts the squares of each ring, outer first; `bars` {ring from 0: [numbers]} are the thick radial lines, each
#: where the segment of that number begins; `unclued` are the rings no clue leads to, cut at their bars into lights.
#: `black` {ring from 0: [numbers]} are squares printed solid black (a black outer square has no radius of its own).
#: `lights` {clue: [x, y, direction, length]} places what is not a whole radius from the segment of its own number, and
#: `marked` {ring from 0: {number: text}} are the squares the page prints something in ("" for an outline alone), each
#: the square of that ring beginning at that segment. `clues` {clue: words, or [words,
#: the count printed over its list] ("6-LETTER RADIAL LIGHTS", Listener 2118)} and `preamble` give the
#: words of a page whose typed picture cut them off. `centre` and `sides` are the puzzle file's own. `doc` is the id of the scan looked at, for a page the ledger does
#: not hold.
#: `circled` {ring from 0: [numbers]} are the squares with a circle or an ellipse printed in them. `dots` lists the dots
#: printed on the lines, each [segments clockwise from the top, rings in from the outer edge], fractions allowed. `turned` is a
#: number for each ring whose dividing lines do not meet those outside it: how many outer segments its first line stands
#: past the top. `cut` {ring from 0: [segments]} are the squares of a ring a line cuts in two, by the segment each whole square begins
#: at: a ring of 15 whose squares at 13 and 27 are cut has 17 (Listener 3689). `pairs` true is a page that clues the segments two at a time and leaves which clue of the two is for which
#: to the solver: 1 and "1-2" are the two for segments 1 and 2, 3 and "3-2" those for 3 and 4. `numberRing` true is an
#: outer ring with nothing in it, for the numbers of the clues, which go in no order the page tells: the rest are then radii
#: from the second ring in (Listener 4218).
#: An ordinary barred grid that is round has `numbers` {ring from 0: [segments]}, where a number is printed, and `inner`
#: {ring from 0: [segments]}, the squares with a thick line on their inner side, beside its `bars`. Its lights, of three
#: squares or more, are read off those, an inner ring's wider square being in the light of each it lies under: clue 6 is the light that goes round from the square of 6, and the clue typed "6-2"
#: the one that goes in from it. `headings` are its two, for the lights round and the lights in: ["ARCS", "RADIALS"].
#: What else a round grid's reading may hold. `ringClues` {ring from 0: {"clues": {typed clue: its printed label or ""},
#: "heading": ...}}: clues for the words round a ring, with nothing said of where each begins (Listener 1015). `names`
#: {typed clue: light}: a clue typed by another name than its light's. `groups` [[label, [radii], [typed clues]]]: clues
#: printed for a few radii together, which clue is whose left to the solver (Listener 3731). `sectors`: the names round
#: the rim (Listener 2670's dartboard). `shaded` {ring from 0: [segments]}. A light in `lights` with a length below 0 goes
#: anticlockwise (Listener 3672), or outwards, and `linked` {first light: [the others]} is one answer over several lights,
#: clued at the first ("28+33", Listener 1603); `unclued` may hold the name of a light no clue is printed for. "3R" or "3*" typed
#: as clue 3's label is the light's `label`.
#: `wraps` true is a page whose radii run on from the innermost ring to the outermost (Listener 1125): `lights` then has
#: every light, a radius of length below 0 reading outwards, and a name that is no number ("1a", "A i") is the label of a
#: word clued by its place in its ring.
#: `looseRings` are rings whose words, bar to bar, the page clues with no number ("unnumbered-1"), under a heading of their
#: own, the second of `headings` (["RADIAL", "ROTARY"], Listener 3954): which clue is for which is left to the solver.
#: `inserted` N beside them is a page whose clues 1 to N are for those words, each clue a word one letter shorter than its light
#: ("obtained by inserting another letter", Listeners 1268 and 1732, whose `dots` stand where the letters go in); `lights` has every radius.
#:
#: A grid of hexagons or triangles says its `shape`, `columns` as in the puzzle file, and `lines`, each [how far in it
#: starts, in half squares, "its tokens"]. For `hex` they are the rows (with `columns`, the upright columns, from the
#: left, each from its top): a number, `.` a plain square, `#` a black one, `_` none. For `triangle` they are the corners
#: where triangles meet, in lines across (without `columns`, upright lines): a number, or `_`. A number has a light round
#: it, and a triangle is there where it touches a number. `sevens` is "all" where each number's own square takes a
#: letter of its light too, or how many of them take the first letter of an answer of seven, where the page does not say
#: which (Listener 3691); `thick` lists the hexagons, [line, place in it] from 0, whose whole outline is thick; `unclued` lists the
#: numbers no clue leads to, and `italic` the clues printed in italics.
#: Where the clues of a grid of hexagons are named by two numbers ("3-14"), each light runs straight from the one to the
#: other and none goes round a number; "1-35 and 2-36" is one answer over two lights. `cuts` lists the pairs of numbers
#: with a thick side between them; `bars` lists any two
#: neighbouring hexagons with one, [line, place, line, place] from 0. A shaded hexagon that is the middle of a light and prints no
#: number is `*`; which of the clues left over is whose is for the solver. `starts` {clue: [line, place, "clockwise" or
#: "anticlockwise"]} is where the page's dot has a light begin, and the way its arrow points. `shortRings` true is a page whose
#: lights leave out a hexagon with a thick side between it and their middle (Listener 3050).
#:
#: Cells of any other shape are {"shape": "tiles", ...}, the `board` just as the puzzle file holds it (docs/PUZZLE_FORMAT.md);
#: the page's clues and lights are typed as those of a grid of squares (--readings, --lists), and seen_shapes() lays it on them;
#: but where the board or its row says the lights itself, tools/tiled_pages.py files the page from --boards.
#:
#: A round grid whose clues each list their squares says `rings`, `black` and `listed`, the letters of its sectors
#: clockwise from the top, or what its rings and sectors are called (listed_round). One whose lights are spelled out by the
#: letters of one sector's squares says `rings`, `sectors` and `coded` (coded_round).
BOARDS_SEEN = Path(__file__).resolve().parent / "data" / "listener_boards_eye.tsv"
BOARD_KEYS = {"black", "rings", "bars", "unclued", "marked", "lights", "clues", "preamble", "doc", "circled", "dots", "turned", "cut",
              "pairs", "numberRing", "numbers", "inner", "headings", "centre", "sides", "noClueList", "starts", "looseRings", "inserted", "openRings",
              "ringClues", "names", "groups", "shaded", "sectors", "wraps", "linked", "spread", "crossings", "lists", "listed", "spiral", "coded", "hub", "paragraphs"}
TILE_KEYS = {"doc", "shape", "net", "bars", "size", *tiled_pages.READ_ONLY, *(key for own in tiles.KEYS.values() for keys in own for key in keys)}
SIX_SIDED_KEYS = {"shape", "columns", "lines", "sevens", "thick", "cuts", "unclued", "italic", "clues", "preamble", "doc",
                  "strips", "bars", "figures", "diagrams", "pieces", "drawn", "starts", "shortRings"}


def seen_boards(path=BOARDS_SEEN):
    """{page: [one reading's grid]} of BOARDS_SEEN's rows that say who looked."""
    out = collections.defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        page, grid, who = line.split("\t")
        grid = json.loads(grid)
        if extra := set(grid) - (TILE_KEYS if grid.get("shape") == "tiles" else SIX_SIDED_KEYS if "shape" in grid else BOARD_KEYS):
            raise ValueError(f"{page}: not a {grid.get('shape', 'round')} grid's: {sorted(extra)}")
        if who.strip():
            out[page].append(grid)
    return dict(out)


def ring_lights(ring, y, squares, black=(), stops=()):
    """The lights of ring `y`, whose squares are held at the columns `squares`, clockwise from its first line: cut where a
    bar ends one (`ring`, the ring's row of `bars`) or one of `stops`, black squares, stands next, the whole ring from the top where
    nothing does."""
    after = dict(zip(squares, squares[1:] + squares[:1], strict=True))
    xs = [x for x in squares if x + 1 not in black]
    cut = [ring[x] in "r+" or after[x] + 1 in stops for x in xs]
    ends = [i for i, end in enumerate(cut) if end]
    order = xs[ends[0] + 1:] + xs[:ends[0] + 1] if ends else xs
    out = [[]]
    for x in order:
        out[-1].append({"x": x, "y": y})
        if cut[xs.index(x)] and x != order[-1]:
            out.append([])
    return [{"cells": cells} for cells in out]


#: The name of a light that runs from one printed number to another, or of one answer over several such lights.
BETWEEN = re.compile(r"\d+-\d+(?: and \d+-\d+)*")


#: A round grid's light that is known by its number, the second of two with "-2"; any other name is the light's label.
NUMBERED = re.compile(r"\d+(?:-\d+)?")


#: What a round grid's clue number may have printed about it: "R" for a word entered backwards, stars,
#: or the small letter of the light that says how the word is entered (Listener 3055's "13e").
MARKED_NUMBER = re.compile(r"\**(\d+)(?:[R*]*|[a-z])")


def round_keys(typed, grid):
    """({reader: {typed clue key: (its light's name, what the page prints about its number or None)}}, None) of a round
    grid, or (None, why it is held). Clues typed <n>-circular (or -clockwise) and <n>-radial are named as the two lights
    of a number are, the one round the ring first; a key the reading's `names` has is the light it says there, and a
    name of letters is read in either case, unless the page has a light of each (Listener 1229's A and a). A label that
    names a light with those `linked` to it ("28+33") is the two lights the reading has."""
    out, said = {}, {}
    letters = {k.lower(): k for k in [*(grid.get("lights") or {}), *(k for ring in (grid.get("ringClues") or {}).values() for k in ring["clues"])]
               if not k[:1].isdigit()}
    for name, t in sorted(typed.items()):
        labels, out[name] = t.get("labels") or {}, {}
        for k in t["clues"]:
            label = re.sub(r"[\s.]", "", re.sub(r"\s*[-\u2010-\u2015]\s*", "-", labels.get(k) or ""))
            way = re.fullmatch(r"(\d+)-(circular|clockwise|radial|back)", k)
            mark = MARKED_NUMBER.fullmatch(label)
            light = (grid.get("names") or {}).get(k) or (k if k in (grid.get("lights") or {}) else letters.get(k.lower())) or k
            if light == k and way:
                light = way[1] + ("-2" if way[2] == "radial" and {f"{way[1]}-circular", f"{way[1]}-clockwise"} & set(t["clues"]) else "")
            if label == next((at[0] for at in grid.get("groups") or () if k in at[2]), None):
                label = ""   # the group's own label
            if label and re.split(r"[-+&]", label) == [k, *(grid.get("linked") or {}).get(k, ())]:
                label = ""
            if label and light == k and k not in (grid.get("names") or {}) and label != k and not (mark and mark[1] == k.split("-")[0]):
                return None, f"held: {name} typed a label beside clue {k}: {labels[k]!r}"
            if light in {at for at, _ in out[name].values()}:
                return None, f"held: {name} typed two clues for light {light}"
            out[name][k] = light, label if mark and label != mark[1] else None
            said.setdefault(light, set()).add(out[name][k][1])
    if odd := sorted(light for light, marks in said.items() if len(marks) > 1):
        who = {name: mark for name, keyed in sorted(out.items()) for light, mark in keyed.values() if light == odd[0] and mark}
        return None, f"held: the readers differ on the label of clue {odd[0]}: " + ", ".join(f"{name} typed a label {mark!r}" for name, mark in who.items())
    return out, None


def starred(key):
    """The number of the clue `key` as a page that stars it prints it: "11-2" is the second clue numbered 11."""
    return re.sub(r"(?<=\d)-\d+$", "", key) + "*"


def board_words(typed, grid):
    """({clue: (words, count)}, each clue under its number, or under its name where that is BETWEEN two numbers, the preamble or None, None) of a page whose grid was seen as `grid`, or (None, None, why
    it is held)."""
    import file_typed_pages   # both import this module
    eye, read, numbers, keyed = grid.get("clues") or {}, {}, {}, {}
    if "shape" not in grid:
        keyed, why = round_keys(typed, grid)
        if why:
            return None, None, why
        typed = {name: {**t, "labels": {}, "clues": {keyed[name][k][0]: c for k, c in t["clues"].items()}} for name, t in typed.items()}
    # a number every reader of a round grid typed with no words, and no reading saw any for, is a light left unclued
    blank = set() if "shape" in grid else {
        k for k in set().union(*(t["clues"] for t in typed.values()))
        if not eye.get(k) and all(k in t["clues"] and not t["clues"][k].get("clue") for t in typed.values())}
    for name, t in sorted(typed.items()):
        labels = {k: re.sub(r"\s*[-\u2010-\u2015]\s*", "-", v).strip(" .") for k, v in (t.get("labels") or {}).items() if v}
        names = {k: v.rstrip("*") for k, v in labels.items() if "shape" in grid and BETWEEN.fullmatch(v.rstrip("*"))}
        if said := {k: v for k, v in labels.items() if k not in names and re.sub(r"[\s.]", "", v) != k
                    and not ("shape" in grid and v == starred(k))}:   # a star beside the number goes with the clue's words
            return None, None, f"held: {name} typed a label beside clue {min(said)}: {said[min(said)]!r}"
        for k, clue in t["clues"].items():
            if k in blank:
                continue
            said_as, k = k, names.get(k, k)
            light = numbers.setdefault(k, f"{len(numbers) + 1}-down")  # settled() keys a light by number and direction
            words, count = seen if isinstance(seen := eye.get(k), list) else (seen or clue.get("clue") or "", clue.get("enum"))
            count = count and re.sub(r"^\d+ words:\s*(?=\d+,)", "", count)  # "5 words: 4, 5, 3, 3, 9"
            count = count and re.sub(r",\s+(?=\d)", ",", count)
            if "shape" in grid and labels.get(said_as) in (starred(k), f"{k}*") and not words.startswith("*"):
                words = f"*{words}"
            read.setdefault(name, {})[light] = file_typed_pages.in_the_words((words, count))
    if stray := sorted(set(eye) - set(numbers)):
        return None, None, f"held: a clue was seen for {stray[0]}, which no reader typed"
    clues, _, _, lines = file_typed_pages.settled(read)
    if lines:
        return None, None, "held: the readers differ on clues: " + " / ".join(lines)
    said = {name: grid.get("preamble") or t["preamble"] for name, t in typed.items() if t.get("preamble")}
    preamble, _ = file_typed_pages.preamble_of(None, said)
    if said and not preamble:
        return None, None, "held: the typed preambles do not agree"
    return {**{k: clues[light] for k, light in numbers.items()}, **dict.fromkeys(blank)}, preamble, None


def six_sided_squares(grid):
    """({(x, y): token} in the axes of the puzzle file, {(line, place): (x, y)}) of a grid of hexagons or triangles."""
    triangles, columns = grid["shape"] == "triangle", grid.get("columns")
    at, placed = {}, {}
    for i, (start, tokens) in enumerate(grid["lines"]):
        for k, token in enumerate(tokens.split()):
            half = start + 2 * k  # how far along its line, in half squares
            if (half - i) % 2:
                raise ValueError(f"line {i} is not half a square along from the one before it")
            # Lines of corners are three half squares apart, and run across the axis that rows of hexagons run along.
            x, y = ((3 * i - half) // 2, half) if triangles else ((half - i) // 2, i)
            if columns:
                x, y = y, x
            if token != "_":
                at[x, y], placed[i, k] = token, (x, y)
    if triangles:
        at |= {(x + dx, y + dy): "." for x, y in at for dx, dy in number_rings.SIX}
    left, top = (min(c[i] for c in at) for i in (0, 1))
    if triangles:
        left -= (left - top) % 3  # keeps the corners where x - y is a multiple of three
    return ({(x - left, y - top): token for (x, y), token in at.items()},
            {k: (x - left, y - top) for k, (x, y) in placed.items()})


def lights_between(clues, squares, numbers, columns):
    """([entries], None) of clues named by the BETWEEN two numbers their light runs straight from and to, or (None, why
    it is held). A light is across where it runs rightwards on the page and else down, or whichever its number has
    free."""
    entries, fetched = [], []
    for name, clue in clues.items():
        lights = []
        for a, b in (pair.split("-") for pair in name.split(" and ")):
            if a not in numbers or b not in numbers:
                return None, f"held: the grid has no number {b if a in numbers else a}, of light {a}-{b}"
            (x, y), (u, v) = numbers[a], numbers[b]
            far = max(abs(u - x), abs(v - y), abs(u + v - x - y))
            step = ((u - x) // (far or 1), (v - y) // (far or 1))
            cells = [(x + i * step[0], y + i * step[1]) for i in range(far + 1)]
            if step not in number_rings.SIX or cells[-1] != (u, v):
                return None, f"held: no straight line of squares runs from {a} to {b}"
            if off := [at for at in cells if squares.get(at, "#") == "#"]:
                return None, f"held: there is no white square at {off[0]}, on light {a}-{b}"
            right = step[0] if columns else 2 * step[0] + step[1]
            lights.append({"number": int(a), "right": right, "label": f"{a}-{b}", "position": {"x": x, "y": y},
                           "length": len(cells), "cells": [{"x": x, "y": y} for x, y in cells], "clue": None,
                           "solution": None})
        text, count = clue
        lights[0]["clue"] = {"text": text, **({"enumeration": count} if count else {})}
        for light in lights[1:]:
            light["clue"] = {"text": f"See {lights[0]['number']}"}
        entries += lights
        fetched += [lights] * (len(lights) > 1)
    taken = set()
    for light in sorted(entries, key=lambda e: e["right"] < 0):
        ways = ("across", "down") if light.pop("right") > 0 else ("down", "across")
        way = next((way for way in ways if (light["number"], way) not in taken), None)
        if not way:
            return None, f"held: more than two lights start at number {light['number']}"
        taken.add((light["number"], way))
        light["direction"] = way
    for lights in fetched:
        lights[0]["group"] = [f"{e['number']}-{e['direction']}" for e in lights]
    return sorted(entries, key=lambda e: (e["number"], e["direction"])), None


def sevens_rule(grid):
    """What `startHidden` says of the numbers' own squares in a six-sided `grid`, by its `sevens`: {} where they stay empty."""
    sevens = grid.get("sevens")
    return {"centre": "first", "centreIn": sevens} if type(sevens) is int else {"centre": "any"} if sevens else {}


def lights_round(clues, squares, numbers, grid):
    """([entries], [lights no clue leads to], None) of a grid with a light round each number, or (None, None, why it is
    held)."""
    silent = {str(k) for k in grid.get("unclued") or ()}
    if odd := set(clues) ^ (set(numbers) - silent) | silent - set(numbers):
        return None, None, f"held: the clues and the numbers in the grid are not the same: {sorted(odd)}"
    entries, unclued = [], []
    for k in sorted(numbers, key=int):
        cells = number_rings.ring(*numbers[k], sevens_rule(grid), number_rings.SIX)
        if off := [at for at in cells if at not in squares or squares[at] == "#"]:
            return None, None, f"held: there is no white square at {off[0]}, beside number {k}"
        if k in silent:
            unclued.append({"cells": [{"x": x, "y": y} for x, y in cells]})
            continue
        text, count = clues[k]
        entries.append({"number": int(k), "direction": "across", "position": {"x": cells[0][0], "y": cells[0][1]},
                        "length": len(cells), "cells": [{"x": x, "y": y} for x, y in cells],
                        "clue": {"text": text, **({"enumeration": count} if count else {})}, "solution": None})
    return entries, unclued, None


#: How many letters go in a light of a page that has answers of seven entered as six ("after the removal of one letter").
ENTERED = {"7": 6}


def drawn_start(middle, first, way):
    """The dot in the hexagon where the page has a light begin, and the arrow round its middle; both places are on the page."""
    (x, y), (u, v) = middle, first
    begin, sign = math.atan2(v - y, u - x), 1 if way == "clockwise" else -1
    turns = [begin + sign * math.pi * k / 8 for k in range(12)]   # not as far as the number's own corner of the hexagon
    return [{"points": [[round(x + (u - x) * 0.75, 2), round(y + (v - y) * 0.75, 2)]]},
            {"points": [[round(x + 0.4 * math.cos(a), 3), round(y + 0.4 * math.sin(a), 3)] for a in turns], "width": "thin", "arrow": True}]


def shaded_middles(clues, squares, placed, bars, grid):
    """(the attributes and entries of a grid of hexagons whose lights go round shaded ones, None), or (None, why it is held). Some of
    those print no number (`*`), and the clues left over are for their lights, by length (Listener 3050)."""
    numbers = {token: at for at, token in squares.items() if token.isdigit()}
    if astray := set(numbers) - set(clues):
        return None, f"held: no clue is typed for {sorted(astray, key=int)}"
    if odd := [name for name, (_, count) in clues.items() if not name.isdigit() or not str(count or "").isdigit()]:
        return None, f"held: a clue of a page with unnumbered lights has no number or no single length: {odd}"
    lights = {}
    for at, token in squares.items():
        if token == "*" or token.isdigit():
            round_it = [(at[0] + dx, at[1] + dy) for dx, dy in number_rings.SIX]
            if off := [c for c in round_it if squares.get(c) != "."]:
                return None, f"held: there is no white square at {off[0]}, beside the shaded one at {at}"
            kept = [c for c in round_it if not grid.get("shortRings") or tuple(sorted((at, c))) not in bars]
            lights[at] = number_rings.clockwise(kept) if len(kept) == len(round_it) else number_rings.arc(kept)
            if not lights[at]:
                return None, f"held: the thick sides of the shaded square at {at} leave no one run of squares round it"
    def size(name):
        count = str(clues[name][1])
        return ENTERED.get(count, int(count))
    starts = {str(k): (placed[line, place], way) for k, (line, place, way) in (grid.get("starts") or {}).items()}
    for name, (first, way) in starts.items():
        light = lights.get(numbers.get(name), [])
        if first not in light or way not in ("clockwise", "anticlockwise") or len(light) != len(number_rings.SIX):
            return None, f"held: light {name} does not begin where `starts` says"
        light = light if way == "clockwise" else light[::-1]
        lights[numbers[name]] = light[light.index(first):] + light[:light.index(first)]
    if odd := [name for name, at in numbers.items() if len(lights[at]) != size(name)]:
        return None, f"held: these lights are not as long as their answers: {sorted(odd, key=int)}"
    def laid(number, cells, clue, **more):
        return {"number": number, "direction": "across", "position": {"x": cells[0][0], "y": cells[0][1]}, "length": len(cells),
                "cells": [{"x": x, "y": y} for x, y in cells], "clue": clue, "solution": None, **more}
    def words(name):
        return {"text": clues[name][0], "enumeration": clues[name][1]}
    entries = [laid(int(name), lights[numbers[name]], words(name)) for name in sorted(numbers, key=int)]
    last, loose = max(map(int, numbers)), sorted((at for at, token in squares.items() if token == "*"), key=lambda at: lights[at][0][::-1])
    bare = [laid(last + n, lights[at], {"lines": []}, unnumbered=True) for n, at in enumerate(loose, 1)]
    among = {n: [f"{e['number']}-across" for e in bare if e["length"] == n] for n in {e["length"] for e in bare}}
    left = sorted(set(clues) - set(numbers), key=int)
    if collections.Counter(map(size, left)) != {n: len(ids) for n, ids in among.items()}:
        return None, f"held: the clues with no number in the grid do not fill its unnumbered lights: {left}"
    entries += bare
    told = [f"{name}-across" for name in sorted(starts, key=int)]
    short = [f"{e['number']}-across" for e in entries if e["length"] < len(number_rings.SIX)]
    return {"startHidden": {"squares": "light", **({"told": told} if told else {}), **({"open": short} if short else {})},
            "marked": [{"x": x, "y": y, "shaded": True} for x, y in sorted(lights, key=lambda at: at[::-1])],
            **({"drawn": [shape for name, (first, way) in starts.items() for shape in drawn_start(
                *on_page([numbers[name], first], squares, grid.get("columns")), way)]} if starts else {}),
            "looseClues": True, "entries": entries,
            "offGrid": [{"label": name, "among": among[size(name)], "clue": words(name)} for name in left]}, None


def lettered_middles(clues, squares):
    """(the attributes and entries of a grid of hexagons whose lights, each round a shaded one, hold the answers to lettered clues, None), or
    (None, why it is held). Each numbered clue is for one of them, most print no number, and its own answer is not entered (ring_lights.LETTERED_ANSWERS)."""
    numbered, lettered = sorted((name for name in clues if name.isdigit()), key=int), [name for name in clues if re.fullmatch("[a-z]", name)]
    middles = {at: token for at, token in squares.items() if token != "."}
    if len({*numbered, *lettered}) != len(clues) or not len(numbered) == len(lettered) == len(middles) or numbered != [str(k) for k in range(1, len(numbered) + 1)]:
        return None, f"held: {len(numbered)} numbered clues and {len(lettered)} lettered ones for {len(middles)} shaded squares"
    printed = {token: at for at, token in middles.items() if token != "*"}
    if astray := set(printed) - set(numbered) or len(printed) != sum(token != "*" for token in middles.values()):
        return None, f"held: these printed numbers are not each one clue's: {astray}"
    rounds = {at: [(at[0] + dx, at[1] + dy) for dx, dy in number_rings.SIX] for at in middles}
    if off := [at for at, cells in rounds.items() if any(squares.get(c) != "." for c in cells)]:
        return None, f"held: the shaded square at {off[0]} has not six white ones round it"
    if odd := [name for name, (_, count) in clues.items() if count and str(count) != str(len(number_rings.SIX))]:
        return None, f"held: these answers do not go round a hexagon: {odd}"
    bare = sorted((at for at, token in middles.items() if token == "*"), key=lambda at: at[::-1])
    entries = []
    for number, at, more in [(int(name), printed[name], {}) for name in sorted(printed, key=int)] + [
            (max(map(int, printed), default=0) + n, at, {"unnumbered": True}) for n, at in enumerate(bare, 1)]:
        cells = number_rings.clockwise(rounds[at])
        entries.append({"number": number, "direction": "across", "position": {"x": cells[0][0], "y": cells[0][1]}, "length": len(cells),
                        "cells": [{"x": x, "y": y} for x, y in cells], "clue": {"lines": []}, "solution": None, **more})
    def words(name):
        text, count = clues[name]
        return {"text": text, **({"enumeration": count} if count else {})}
    among = [f"{e['number']}-across" for e in entries]
    return {"startHidden": {"squares": "light"}, "marked": [{"x": x, "y": y, "shaded": True} for x, y in sorted(middles, key=lambda at: at[::-1])],
            "looseClues": True, "entries": entries,
            "offGrid": [{"label": name, "notEntered": True, "clue": words(name)} for name in numbered]
            + [{"label": name, "among": among, "clue": words(name)} for name in sorted(lettered)]}, None


def on_page(places, squares, columns):
    """Where the middles of hexagons at `places` lie, from the centre of the whole board (web/app/board.js `hex`)."""
    def middle(at):
        x, y = at
        return (x * math.sqrt(3) / 2, y + x / 2) if columns else (x + y / 2, y * math.sqrt(3) / 2)
    centre = [(min(axis) + max(axis)) / 2 for axis in zip(*map(middle, squares))]
    return [tuple(a - b for a, b in zip(middle(at), centre)) for at in places]


def boxed(squares, bars):
    """Does every numbered square stand in a box of its own, barred from each unnumbered square it touches (Listener 2917,
    whose numbers are printed round the outside of the grid)? Such a square takes no letter."""
    return all(tuple(sorted(((x, y), (x + dx, y + dy)))) in bars for (x, y), token in squares.items() if token.isdigit()
               for dx, dy in number_rings.SIX if squares.get((x + dx, y + dy)) == ".")


def word_squares(entry, bars):
    """The light with only the squares its words fill: those no bar cuts off from both its neighbours on the line."""
    run = [(c["x"], c["y"]) for c in entry["cells"]]
    joined = [tuple(sorted(pair)) not in bars for pair in zip(run, run[1:])]
    cells = [{"x": x, "y": y} for i, (x, y) in enumerate(run) if any(joined[max(i - 1, 0):i + 1])]
    return {**entry, "cells": cells, "length": len(cells), "position": dict(cells[0])}


def six_sided_puzzle(clues, grid, preamble=None):
    """(the attributes and entries of a page with a grid of hexagons or triangles, None), or (None, why it is held)."""
    squares, placed = six_sided_squares(grid)
    numbers = {token: at for at, token in squares.items() if token.isdigit()}
    cols, rows = (max(at[i] for at in squares) + 1 for i in (0, 1))
    board = {"shape": grid["shape"], **({"columns": True} if grid.get("columns") else {})}
    unclued, straight, middles = [], all(BETWEEN.fullmatch(name) for name in clues), grid["shape"] == "hex" and "*" in squares.values()
    if middles:
        entries, why = [], None
    elif straight:
        entries, why = lights_between(clues, squares, numbers, grid.get("columns"))
    else:
        entries, unclued, why = lights_round(clues, squares, numbers, grid)
    if why:
        return None, why
    lit = {(c["x"], c["y"]) for e in entries + unclued for c in e["cells"]}
    unclued += ({"cells": [{"x": x, "y": y}]} for y, x in sorted((y, x) for (x, y), token in squares.items() if token == "." and (x, y) not in lit))
    bars = {tuple(sorted((at, (at[0] + dx, at[1] + dy)))) for at in (placed[i, k] for i, k in grid.get("thick") or ())
            for dx, dy in number_rings.SIX if (at[0] + dx, at[1] + dy) in squares}
    bars |= {tuple(sorted(numbers[str(k)] for k in pair)) for pair in grid.get("cuts") or ()}
    for a, b, c, d in grid.get("bars") or ():
        (x, y), (u, v) = placed[a, b], placed[c, d]
        if (u - x, v - y) not in number_rings.SIX:
            return None, f"held: a bar stands between two squares that do not touch: {[a, b, c, d]}"
        bars.add(tuple(sorted(((x, y), (u, v)))))
    page = {}
    if middles:
        page, why = lettered_middles(clues, squares) if number_rings.LETTERED_ANSWERS.search(preamble or "") else shaded_middles(clues, squares, placed, bars, grid)
        if why:
            return None, why
        entries = page.pop("entries")
        lit = {(c["x"], c["y"]) for e in entries for c in e["cells"]}
        unclued = [u for u in unclued if (u["cells"][0]["x"], u["cells"][0]["y"]) not in lit]
    if straight and boxed(squares, bars):
        entries = [word_squares(e, bars) for e in entries]
        lit = {(c["x"], c["y"]) for e in entries for c in e["cells"]}
        unclued = [{"cells": [{"x": x, "y": y}]} for y, x in sorted((y, x) for (x, y), token in squares.items() if token == "." and (x, y) not in lit)]
    for e in entries:
        first, across = e["cells"][0], e["direction"] == "across"
        if straight and e["cells"] == [{"x": first["x"] + across * i, "y": first["y"] + (not across) * i} for i in range(len(e["cells"]))]:
            del e["cells"]  # the plain run of its direction, which the file leaves unsaid
        if (e["label"] if straight else e["number"]) in (grid.get("italic") or ()):
            e["clue"]["italics"] = [{"at": 0, "length": len(e["clue"]["text"])}]
    blank = ["".join("." if (x, y) in squares else "o" for x in range(cols)) for y in range(rows)]
    return {"dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line",
            **({} if straight or middles else {"startHidden": sevens_rule(grid) or True}),
            "board": {**board, **({"bars": [[*a, *b] for a, b in sorted(bars)]} if bars else {})},
            **({"blank": blank} if any("o" in row for row in blank) else {}),
            "squareLabels": [[t if (t := squares.get((x, y), "")).isdigit() else "" for x in range(cols)]
                             for y in range(rows)],
            **page, "entries": entries, **({"unclued": unclued} if unclued else {})}, None


def strip_puzzle(clues, preamble, grid, told):
    """(the attributes and entries of a board of triangles that prints its numbers in them and leaves the way each light runs
    to the solver, None), or (None, why it is held). A strip of `grid` is [how far its first triangle's middle stands from
    the left, in half sides, its triangles left to right], and points up at first where that and its place from 0 add up
    to an odd number. A bar is [strip, half sides, strip, half sides], the two triangles it stands between. Several `diagrams`
    (open_grid.diagram_faults) stand one above the other, an empty strip between, and a clue is named by its list: "Diagram A 1"."""
    import file_typed_pages   # both import this module
    import open_grid
    words, way = told or ("", None)
    if way != "strips" or " ".join(words.split()) not in " ".join((preamble or "").split()):
        return None, "held: no row says in the preamble's words that lights run along the strips of triangles"
    tokens = {(i, start + k): token for i, (start, line) in enumerate(grid["strips"]) for k, token in enumerate(line.split())}
    # half a side is a column of the net; the triangles of strip i stand one or two thirds of its depth down
    at = {(i, k): (k, (3 * i + 1 + (i + k) % 2 - k - 1) // 2) for i, k in tokens}
    top, left = min(y for _, y in at.values()), min(x for x, _ in at.values())
    corner = next((k - (3 * i - k - 1) // 2) % 3 for i, k in tokens if (i + k) % 2)  # the point of one that stands up
    left -= (left - top - corner) % 3  # keeps the corners where x - y is a multiple of three
    at = {key: (x - left, y - top) for key, (x, y) in at.items()}
    cols, rows = (max(sq[i] for sq in at.values()) + 1 for i in (0, 1))
    names = [[""] * cols for _ in range(rows)]
    for key, token in tokens.items():
        names[at[key][1]][at[key][0]] = "" if token == "." else token
    lines, printed = file_typed_pages.open_lines(clues), collections.Counter(token for token in tokens.values() if token != ".")
    apart, under = {key: grid[key] for key in ("diagrams", "pieces", "drawn") if key in grid}, None
    for line in lines if "diagrams" in apart else ():
        title, _, name = line["label"].rpartition(" ")
        line.update({"label": name, **({"heading": title} if title != under else {})})
        under = title
    if "diagrams" not in apart and (odd := sorted(n for n in {*printed, *(line.get("label") for line in lines)} if printed[n] != 1 or
                     not any(line.get("label") == n for line in lines))):
        return None, f"held: these are not one printed number with a clue: {odd[:5]}"
    entries = []
    for i in sorted({i for i, _ in tokens}):
        run = [at[key] for key in sorted(tokens) if key[0] == i]
        entries.append({"number": len(entries) + 1, "direction": "across", "position": {"x": run[0][0], "y": run[0][1]}, "length": len(run),
                        **({"cells": [{"x": x, "y": y} for x, y in run]} if len(run) > 1 else {}), "clue": {"lines": []}, "solution": None})
    bars = sorted(sorted((at[a, b], at[c, d])) for a, b, c, d in grid.get("bars") or ())
    white = set(at.values())
    body = {"dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line", "looseClues": True,
            "openGrid": {"way": way, **{key: apart[key] for key in ("diagrams", "pieces") if key in apart}},
            **({"drawn": apart["drawn"]} if "drawn" in apart else {}),
            "board": {"shape": "triangle", "columns": True, **({"bars": [[*a, *b] for a, b in bars]} if bars else {})},
            "blank": ["".join("." if (x, y) in white else "o" for x in range(cols)) for y in range(rows)],
            "squareLabels": names, "entries": entries, "offGrid": lines,
            **({"figures": grid["figures"]} if "figures" in grid else {})}
    return (None, f"held: {why[0]}") if (why := open_grid.faults({**body, "preamble": preamble})) else (body, None)


def sixways_puzzle(clues, preamble, grid, told):
    """(the attributes and entries of a `hex` board with no bars that prints its numbers in it and leaves which of the six
    ways each light runs to the solver (Listener 3527), None), or (None, why it is held). `lines` is as on any board of
    hexagons, each token a number or "."; the entries are its rows."""
    import file_typed_pages   # both import this module
    import open_grid
    words, way = told
    if " ".join(words.split()) not in " ".join((preamble or "").split()):
        return None, "held: no row says in the preamble's words that lights run any of six ways"
    if grid.get("bars") or grid.get("columns"):
        return None, "held: a board of hexagons whose lights run any of six ways, with bars or in columns, is not read"
    squares, _ = six_sided_squares(grid)
    cols, rows = (max(at[i] for at in squares) + 1 for i in (0, 1))
    lines, printed = file_typed_pages.open_lines(clues), collections.Counter(t for t in squares.values() if t != ".")
    clued = {line.get("label") for line in lines}
    if odd := sorted(n for n in {*printed, *clued} if printed[n] != 1 or n not in clued):
        return None, f"held: these are not one printed number with a clue: {odd[:5]}"
    entries = []
    for y in range(rows):
        run = sorted(x for x, line in squares if line == y)
        entries.append({"number": y + 1, "direction": "across", "position": {"x": run[0], "y": y}, "length": len(run),
                        "clue": {"lines": []}, "solution": None})
        if run != list(range(run[0], run[0] + len(run))):
            return None, f"held: row {y + 1} of the hexagons has a gap in it"
    body = {"dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line", "looseClues": True,
            "openGrid": {"way": way}, "board": {"shape": "hex"},
            "blank": ["".join("." if (x, y) in squares else "o" for x in range(cols)) for y in range(rows)],
            "squareLabels": [[t if (t := squares.get((x, y), ".")) != "." else "" for x in range(cols)] for y in range(rows)],
            "entries": entries, "offGrid": lines}
    return (None, f"held: {why[0]}") if (why := open_grid.faults({**body, "preamble": preamble})) else (body, None)


def listed_round(typed, grid):
    """(a round grid whose clues each list their squares, or None; why it is held). `listed` has the letters of its sectors,
    clockwise from the top, and a square is named by its sector's letter and its ring's number, 1 the innermost; or it is
    {"rings": what the page calls each ring, outermost first, "sectors": each sector, clockwise from the top}, and a square
    is named by its ring and then its sector (Listener 1671's latitude and time zone). `marked` is as on other round grids,
    with no text."""
    import file_typed_pages
    rings, sectors = grid["rings"], grid["listed"]
    heads = None
    if isinstance(sectors, dict):
        heads, sectors = sectors["rings"], sectors["sectors"]
    if set(rings) != {len(sectors)} or heads and len(heads) != len(rings):
        return None, "held: `listed` is a name for each square of every ring"
    black = {int(y): set(at) for y, at in (grid.get("black") or {}).items()}
    names = [["" if x + 1 in black.get(y, ()) else f"{heads[y]}{letter}" if heads else f"{letter}{len(rings) - y}"
              for x, letter in enumerate(sectors)] for y in range(len(rings))]
    mark = {int(y) * len(sectors) + int(number): {} for y, at in (grid.get("marked") or {}).items() for number in at}
    size = {"rows": len(rings), "columns": len(sectors), "highest_number": None}
    body, why = file_typed_pages.listed_puzzle({name: {**t, "diagram": size} for name, t in typed.items()}, [],
                                               marks=[mark, mark] if mark else (),   # the two rows that agree
                                               named={"names": names, "axes": None, "unclued": ""})
    return ({**body, "board": {"shape": "round", "rings": rings}} if body else None), why


def coded_round(typed, grid):
    """(the attributes and entries of a page with a round grid cut into named sectors, each with its squares lettered alike,
    None), or (None, why it is held). `sectors` has the sectors' names, clockwise from the top, and `coded` the letters of
    one sector's squares, a string for each ring from the outermost in. A lettered clue is a sector's: its label lists, a
    string of those letters to each, the squares its answers fill, and its words clue them all (Listener 2746's "A: bpfmek
    chqaldn goij", 6;7;4). Each string is a light and each such clue a line with that many `answers`. A clue with no number
    is a line that no light names, and every ring is a light the page clues nowhere. `headings` are two, over the sectors'
    clues and over those with no number, and a reader may have typed them after the preamble; `hub` is the word in the middle."""
    rings, sectors, coded = grid["rings"], grid.get("sectors") or [], grid["coded"]
    if extra := sorted(set(grid) - {"rings", "sectors", "coded", "bars", "centre", "headings", "hub", "clues", "preamble", "doc"}):
        return None, f"held: a `coded` round grid says nothing of {extra[0]}"
    letters, cols = "".join(coded), rings[0]
    if not sectors or len(set(sectors)) != len(sectors) or len(set(letters)) != len(letters) or [len(ring) * len(sectors) for ring in coded] != rings:
        return None, "held: `coded` is a letter for each square of one of the `sectors`, ring by ring from the outermost in"
    codes = {}
    for name, t in typed.items():
        for k, label in (t.get("labels") or {}).items():
            said = re.fullmatch(r"(\w+)\s*[:.]?\s+([a-z]+(?:\s+[a-z]+)*)", label or "")
            if said and said[1] in sectors and said[1].lower() == k.lower():
                codes.setdefault(said[1], {})[name] = said[2].split()
    if odd := [s for s in sectors if len(codes.get(s, ())) != len(typed) or len(set(map(tuple, codes[s].values()))) != 1]:
        return None, f"held: the readers do not give sector {odd[0]} one list of its lights' squares"
    codes = {s: next(iter(said.values())) for s, said in codes.items()}
    if odd := [s for s in sectors if sorted("".join(codes[s])) != sorted(letters)]:
        return None, f"held: the lights of sector {odd[0]} do not fill each of its squares once"
    heads = grid.get("headings") or []
    if heads and (len(heads) != 2 or not all(heads)):
        return None, "held: `headings` are two, over the sectors' clues and over those with no number"
    last = re.compile(r"\s+" + r"\s+".join(map(re.escape, " ".join(heads).split())) + r"\s*$") if heads else None
    typed = {name: {**t, "preamble": last.sub("", t["preamble"])} if last and t.get("preamble") else t for name, t in typed.items()}
    bare = {name: {**t, "labels": {k: v for k, v in (t.get("labels") or {}).items() if k.upper() not in codes}} for name, t in typed.items()}
    clues, preamble, why = board_words(bare, {k: v for k, v in grid.items() if k not in ("coded", "sectors", "headings", "hub")})
    if why:
        return None, why
    keys = {k.upper(): k for k in clues if not k.startswith("unnumbered-")}
    if set(keys) != set(sectors) or None in clues.values():
        return None, f"held: the clues are not one for each sector and some with no number: {sorted(set(keys) ^ set(sectors))}"
    apiece, wide = cols // len(sectors), [cols // n for n in rings]
    at = {letter: (i * wide[y], y) for y, ring in enumerate(coded) for i, letter in enumerate(ring)}
    names = [["" if x % wide[y] else sectors[x // apiece] + coded[y][x % apiece // wide[y]] for x in range(cols)] for y in range(len(rings))]
    entries, lines = [], []
    for sector in sorted(sectors):
        text, count = clues[keys[sector]]
        if enumeration.counts(count or "") != [len(code) for code in codes[sector]]:
            return None, f"held: clue {sector} counts {count}, and lists squares for {[len(code) for code in codes[sector]]}"
        lines.append({"label": sector, "answers": len(codes[sector]), "clue": {"text": text, "enumeration": count}})
        for code in codes[sector]:
            cells = [{"x": sectors.index(sector) * apiece + at[c][0], "y": at[c][1]} for c in code]
            entries.append({"number": len(entries) + 1, "direction": "across", "route": " ".join(sector + c for c in code), "position": cells[0],
                            "length": len(cells), "cells": cells, "clue": {"lines": [len(lines)]}, "solution": None})
    loose = [{"clue": {"text": text, **({"enumeration": count} if count else {})}}
              for _, (text, count) in sorted(((k, c) for k, c in clues.items() if k.startswith("unnumbered-")), key=lambda kc: int(kc[0].split("-")[1]))]
    if heads and not loose:
        return None, "held: `headings` has one for clues with no number, and none is typed"
    for of, head in zip((lines, loose), heads):
        of[0] = {"heading": head, **of[0]}
    bars = [["."] * cols for _ in rings]
    for y, thick in (grid.get("bars") or {}).items():
        for number in thick:
            if (number - 1) % wide[int(y)]:
                return None, f"held: no square of ring {y} begins at segment {number}"
            bars[int(y)][(number - 1 - wide[int(y)]) % cols] = "r"
    return {"dimensions": {"cols": cols, "rows": len(rings)}, "lightPaths": "listed", "looseClues": True,
            "board": {"shape": "round", **({"rings": rings} if set(wide) != {1} else {}), "sectors": sectors, **({"centre": grid["centre"]} if "centre" in grid else {})},
            **({"bars": ["".join(row) for row in bars]} if grid.get("bars") else {}), "squareLabels": names, "entries": entries, "offGrid": lines + loose,
            **({"drawn": [{"words": grid["hub"], "at": [0, 0], "size": 0.6}]} if grid.get("hub") else {}),
            "unclued": [{"cells": [{"x": x, "y": y} for x in range(0, cols, wide[y])]} for y in range(len(rings))],
            **({"preamble": preamble} if preamble else {})}, None


#: Which way the words of each ring run, in the preamble's own words, its rings counted from the outermost: "Rings 3 and 5
#: read clockwise, rings 2 and 4 anticlockwise" (Listener 3995).
RING_WAYS = re.compile(r"\brings?\s+(\d+(?:(?:,\s*|,?\s+and\s+)\d+)*)\s+(?:(?:is|are)\s+)?(?:(?:read|run)s?\s+)?(anti-?clockwise|clockwise)\b", re.IGNORECASE)


def ring_ways(text):
    """{ring: whether its words run clockwise} by the preamble `text`, and {} where it says it of one ring twice."""
    said = [(int(n), m[2].lower() == "clockwise") for m in RING_WAYS.finditer(text or "") for n in re.findall(r"\d+", m[1])]
    return dict(said) if len(dict(said)) == len(said) else {}


def paragraph_round(typed, grid):
    """(the attributes and entries of a round page whose clues run together in paragraphs, None), or (None, why it is held):
    `paragraphs` is true (Listener 3995). `black` are the places with no square, so a radius starts at the first square its
    segment has, and the words of a ring lie in the runs between them. The preamble says the rest. The radii go in groups of
    so many, clockwise from the top (unclued_counts.groups_said): paragraph <n> clues all of group n but the unclued, so its
    line has the group `among`, its `answers`, and as `spare` the lights it has no clue for. And it says which rings hold
    clued words and which way each runs (ring_ways): paragraph <r>-2 is ring r's, whose every run of two squares or more is
    an open chain, a whole ring from the top. How many answers a ring's paragraph has the page leaves open, and so does its
    line. `headings` are two, over the groups' paragraphs and the rings'. A group's number is drawn outside the rim, over its
    middle segment."""
    if extra := sorted(set(grid) - {"rings", "black", "paragraphs", "centre", "headings", "clues", "preamble", "doc"}):
        return None, f"held: a round grid clued in `paragraphs` says nothing of {extra[0]}"
    rings, heads = grid["rings"], grid.get("headings") or []
    cols, rows = rings[0], len(rings)
    if any(cols % n for n in rings):
        return None, f"held: rings {rings} do not share the segments of the outer one"
    wide, shape = [cols // n for n in rings], {"shape": "round", "rings": rings}
    black = {int(y): set(at) for y, at in (grid.get("black") or {}).items()}
    if bad := [(y, n) for y, at in sorted(black.items()) for n in sorted(at) if not (0 <= y < rows and 0 < n <= cols) or (n - 1) % wide[y]]:
        return None, f"held: no square of ring {bad[0][0]} begins at segment {bad[0][1]}"
    if len(heads) != 2 or not all(heads):
        return None, "held: `headings` are two, over the groups' paragraphs and the rings'"
    clues, preamble, why = board_words(typed, {k: v for k, v in grid.items() if k not in ("paragraphs", "headings")})
    if why:
        return None, why
    if not (group := unclued_counts.groups_said(preamble)):
        return None, "held: the preamble does not say how many radii a paragraph's group has, and how many of them it clues"
    size, spare, answers = group
    if not (ways := ring_ways(preamble)) or any(not 0 < ring <= rows for ring in ways):
        return None, "held: the preamble does not say which way the words of each ring run"
    numbers = [str(n) for n in range(1, cols // size + 1)]
    if cols % size or set(clues) != {*numbers, *(f"{ring}-2" for ring in ways)} or not all(clues.values()):
        return None, f"held: the paragraphs are not one for each {size} radii and one for each of rings {sorted(ways)}: {sorted(clues)}"
    held = [[number_rings.held(shape, cols, x, y) for y in range(rows)] for x in range(cols)]
    white = [[held[x][y] + 1 not in black.get(y, ()) for y in range(rows)] for x in range(cols)]
    tops = [column.index(True) if True in column else rows for column in white]
    if gap := [x + 1 for x, top in enumerate(tops) if rows - top < 2 or not all(white[x][top:])]:
        return None, f"held: segment {gap[0]} is no radius of two squares or more that runs unbroken to the middle"
    radii = [[{"x": held[x][y], "y": y} for y in range(top, rows)] for x, top in enumerate(tops)]
    words = [light["cells"][::1 if clockwise else -1] for ring, clockwise in ways.items()
             for light in ring_lights(["."] * cols, ring - 1, list(range(0, cols, wide[ring - 1])), black.get(ring - 1, ()), black.get(ring - 1, ()))
             if len(light["cells"]) > 1]
    # the page numbers no square: the words round the rings take the first numbers of ours, and the radii the rest, each in reading order
    entries, ids = [], {}
    for way, run in [*(("across", cells) for cells in sorted(words, key=lambda cells: (cells[0]["y"], cells[0]["x"]))),
                     *(("down", radii[x]) for x in sorted(range(cols), key=lambda x: (tops[x], x)))]:
        first, number = run[0], len(entries) + 1
        plain = all(c == ({"x": first["x"] + i, "y": first["y"]} if way == "across" else {"x": first["x"], "y": first["y"] + i}) for i, c in enumerate(run))
        if way == "down":
            ids[first["x"]] = f"{number}-down"
        entries.append({"number": number, "direction": way, "unnumbered": True, **({"chain": "open"} if way == "across" else {}), "position": first,
                        "length": len(run), **({} if plain else {"cells": run}), "clue": {"lines": []}, "solution": None})

    def worded(key):
        text, count = clues[key]
        return {"text": text, **({"enumeration": count} if count else {})}
    lines = [{"label": n, "answers": answers, "among": [ids[x] for x in range(i * size, (i + 1) * size)], "spare": spare, "clue": worded(n)}
             for i, n in enumerate(numbers)]
    round_lines = [{"label": str(ring), "clue": worded(f"{ring}-2")} for ring in sorted(ways)]
    for of, head in zip((lines, round_lines), heads):
        of[0] = {"heading": head, **of[0]}
    body = {"dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line", "looseClues": True,
            "board": {**shape, **({"centre": grid["centre"]} if "centre" in grid else {})},
            **({"blank": ["".join("." if white[x][y] else "o" for x in range(cols)) for y in range(rows)]} if any(black.values()) else {}),
            "squareLabels": [[""] * cols for _ in rings], "entries": entries, "offGrid": lines + round_lines,
            **({"preamble": preamble} if preamble else {})}
    hole, middles = drawn_art.Grid(body, ()).hole, [i * size + size // 2 for i in range(len(numbers))]
    # just outside the first square its segment has, where the page's rim steps in
    at = [(hole + rows - tops[x] + 0.45, (x + 0.5) * 2 * math.pi / cols) for x in middles]
    return {**body, "drawn": [{"words": n, "at": [round(r * math.sin(a), 2), round(-r * math.cos(a), 2)], "size": 0.5}
                              for n, (r, a) in zip(numbers, at)]}, None


def board_puzzle(typed, readings, told=None, pid=None):
    """(the attributes and entries of a page whose grid is no rectangle, None), or (None, why it is held). `typed`: its
    readers' whole answers ({name: {"clues", "labels", "preamble"}}); `readings`: seen_boards'."""
    if len(readings) < 2 or any(r != readings[0] for r in readings):
        shape = readings[0].get("shape", "round") if readings else "board"
        return None, f"held: a {shape} grid, and no two readings of which agree are typed"
    if len(typed) < 2:
        return None, "held: one reader alone typed the page"
    grid = readings[0]
    if "listed" in grid:
        return listed_round(typed, grid)
    if "coded" in grid:
        return coded_round(typed, grid)
    if "paragraphs" in grid:
        return paragraph_round(typed, grid)
    if grid.get("shape") == "tiles" and tiled_pages.takes(grid):
        return tiled_pages.tiled_puzzle(typed, grid, pid)
    if grid.get("shape") == "tiles":
        return None, "held: the lights of a board of tiles are typed as a grid's, under --readings or --lists"
    clues, preamble, why = board_words(typed, grid)
    if not why and grid.get("noClueList"):
        return tiled_pages.ring_of_digits(preamble, grid) if not clues else (None, "held: a page with no clue, and clues are typed")
    if not why and "strips" in grid:
        body, why = strip_puzzle(clues, preamble, grid, told)
    elif not why and grid.get("shape") == "hex" and told and told[1] == "sixways":
        body, why = sixways_puzzle(clues, preamble, grid, told)
    else:
        if "shape" not in grid and grid.get("lists") and not why:   # a star beside a list's number goes with the clue's words
            keyed = next(iter(round_keys(typed, grid)[0].values()))
            grid = {**grid, "starred": {light for light, mark in keyed.values() if mark and re.fullmatch(r"\*+\d+", mark)}}
        body, why = (None, why) if why else six_sided_puzzle(clues, grid, preamble) if "shape" in grid else round_puzzle(clues, grid)
    if why:
        return None, why
    if number_rings.outside_faults(page := {**body, "preamble": preamble or ""}):
        body = number_rings.with_outside(page, body)
    if "shape" not in grid:
        keyed = next(iter(round_keys(typed, grid)[0].values()))
        marks = {light: mark for light, mark in keyed.values() if mark and light not in grid.get("starred", ())}
        if grid.get("lists") and marks:
            return None, f"held: `lists` number each light as its list does, and a reader typed {min(marks.values())!r}"
        both = collections.Counter(e["number"] for e in body["entries"])
        for e in body["entries"]:
            # the second light of a number that has two is <n>-2, as barred_round() names it
            light = f"{e['number']}-2" if both[e["number"]] > 1 and e["direction"] == "down" else str(e["number"])
            if light in marks and not e.get("unnumbered"):
                e["label"] = marks[light]
        if grid.get("inserted"):   # the star the page prints beside the number of a clue with no light of its own
            for line in body["offGrid"]:
                line["label"] = marks.get(line.get("label"), line.get("label"))
    return {**body, **({"preamble": preamble} if preamble else {})}, None


def barred_round(grid, bars, shape, black):
    """({clue: its light, [x, y, direction, length]}, {(x, y): printed number}, None) of a barred round grid whose numbers are
    printed where the reading says, or (None, None, why it is held). A square of an inner ring may lie under several of the
    ring outside it (`shape`, the puzzle's `board`), and the lights in from each of those all go through it."""
    rings, cols = grid["rings"], grid["rings"][0]
    if {"lights", "pairs", "numberRing"} & set(grid):
        return None, None, "held: a barred round grid has its lights read off its bars"
    starts = [[number_rings.held(shape, cols, x, y) for x in range(cols)] for y in range(len(rings))]
    if y := next((y for y in range(1, len(rings)) if any(starts[y][x] != starts[y][at] for x, at in enumerate(starts[y - 1]))), None):
        return None, None, f"held: a square of ring {y - 1} lies over two of ring {y}, so the light in from it is not known"
    at = [(n - 1, int(y)) for y, segments in sorted(grid["numbers"].items(), key=lambda kv: int(kv[0])) for n in segments]
    printed = {sq: str(k) for k, sq in enumerate(at, 1)}
    runs = {}
    if "spiral" in shape:   # the rings end to end, one line of squares from the outside in
        ends = [i + 1 for i, side in enumerate("".join(bars)) if side in "r+"]
        runs = {(a % cols, a // cols, "across"): b - a for a, b in itertools.pairwise(sorted({0, *ends, cols * len(rings)}))}
    for y, row in enumerate(bars):
        if "spiral" not in shape and (set(row) & set("r+") or black.get(y)):  # a ring nothing cuts has no first square, so no light
            runs |= {(light["cells"][0]["x"], y, "across"): len(light["cells"])
                     for light in ring_lights(row, y, number_rings.ring_squares(shape, cols, y), black.get(y, ()), black.get(y, ()))}
    for x in range(cols):
        top = 0
        for y, row in enumerate(bars):
            if starts[y][x] + 1 in black.get(y, ()):   # a square with no letter: the light above it ends, the next starts inside it
                if y > top:
                    runs[starts[top][x], top, "down"] = y - top
                top = y + 1
            elif row[starts[y][x]] in "b+" or y == len(bars) - 1:
                runs[starts[top][x], top, "down"], top = y + 1 - top, y + 1
    # a ring no clue leads to may print no number where its words begin: round_puzzle cuts it at its bars
    runs = {(x, y, way): n for (x, y, way), n in runs.items() if n > 2 and (way == "down" or (x, y) in printed or y not in (grid.get("unclued") or ()))}
    if odd := sorted({(x, y) for x, y, _ in runs} ^ set(printed)):
        x, y = odd[0]
        return None, None, (f"held: ring {y}, segment {x + 1}: " + (f"no light starts at the number {printed[x, y]}" if (x, y) in printed
                                                                    else "a light starts, and no number is printed"))
    lights = {}
    for (x, y), k in printed.items():
        ways = [way for way in ("across", "down") if (x, y, way) in runs]
        lights |= {k if i == 0 else f"{k}-2": [x, y, way, runs[x, y, way]] for i, way in enumerate(ways)}
    return lights, printed, None


def without_number_ring(grid):
    """The reading of a page whose outer ring takes the clues' numbers, as one of the rings inside it."""
    def inner(value):
        return {str(int(y) - 1): at for y, at in value.items()}
    out = {k: v for k, v in grid.items() if k != "numberRing"}
    out |= {k: grid[k][1:] for k in ("rings", "turned") if k in grid}
    out |= {k: inner(grid[k]) for k in ("bars", "marked", "circled", "cut") if k in grid}
    out |= {"unclued": [y - 1 for y in grid["unclued"]]} if "unclued" in grid else {}
    return out | ({"dots": [[x, y - 1] for x, y in grid["dots"]]} if "dots" in grid else {})


def loose_radii(clues, entries, pairs):
    """(`entries`, a radius each, and the clue lines of a page that leaves which clue is for which radius to the solver): any
    of them, by the clues' numbers alone, or, on a page of `pairs`, one of two side by side. (None, None, why) if held."""
    lines = []
    if pairs:
        if odd := set(clues) ^ {name for k in range(1, len(entries), 2) for name in (str(k), f"{k}-2")} or len(entries) % 2:
            return None, None, f"held: the clues are not two for each two radii: {sorted(odd) if isinstance(odd, set) else len(entries)}"
        for k in range(1, len(entries), 2):
            lines += [{"label": str(k), "among": [f"{k}-down", f"{k + 1}-down"], "clue": clues[name]} for name in (str(k), f"{k}-2")]
    else:
        if odd := set(clues) ^ {str(k) for k in range(1, len(entries) + 1)}:
            return None, None, f"held: the clues are not numbered 1 to {len(entries)}, one for each radius: {sorted(odd)}"
        lines = [{"label": str(k), "clue": clues[str(k)]} for k in range(1, len(entries) + 1)]
    if any(line["clue"] is None for line in lines):
        return None, None, "held: a clue with no words, and which radius it is for is not known"
    for line in lines:
        text, count = line["clue"]
        line["clue"] = {"text": text, **({"enumeration": count} if count else {})}
    return [{**e, **({} if pairs else {"unnumbered": True}), "clue": {"lines": []}} for e in entries], lines, None


#: The radii a clue's word is spread over, printed after it: "(11, 8, 19, 4, 11)".
SPREAD = re.compile(r"\(\s*(\d+(?:\s*,\s*\d+)+)\s*\)\s*$")


def spread_round(clues, grid):
    """A round grid whose radii are given no clue, each printed clue's word being spread over the radii listed after it, a
    letter to each (`offGrid` `spread`, Listener 1536). The counts of each radius's number in the lists must be its
    squares."""
    radii, body_grid = [str(x + 1) for x in range(grid["rings"][0])], {k: v for k, v in grid.items() if k != "spread"}
    body, why = round_puzzle(dict.fromkeys(radii, ("?", None)), body_grid)
    if why:
        return None, why
    lines = []
    for name, (text, count) in clues.items():
        if not (listed := SPREAD.search(text or "")):
            return None, f"held: clue {name} lists no radii after its words"
        lines.append({"label": name, "spread": [f"{int(n)}-down" for n in listed[1].split(",")],
                      "clue": {"text": text, **({"enumeration": count} if count else {})}})
    given = collections.Counter(lid for line in lines for lid in line["spread"])
    held = {f"{e['number']}-{e['direction']}": e["length"] for e in body["entries"]}
    if given != held:
        off = sorted(k for k in set(given) | set(held) if given[k] != held.get(k))
        return None, f"held: the clues give {[given[k] for k in off]} letters to {off}, which have {[held.get(k) for k in off]} squares"
    entries = [{**e, "clue": {"lines": []}} for e in body["entries"]]
    return {**body, "looseClues": True, "entries": entries, "offGrid": lines}, None


#: A clue for the square a light of the rings, "A", and a radius, "3", share: "A3".
CROSSING = re.compile(r"([A-Z])(\d+)")


def crossing_round(clues, grid):
    """A round number puzzle whose lights are given no clue, each printed clue being of a light round a ring and a radius
    that cross, named together (`offGrid` `noAnswer`, Listener 4010). Every radius is a light, the lights round the rings
    are the reading's `lights`, and each clue's two must cross."""
    rings = [str(x + 1) for x in range(grid["rings"][0])] + list(grid.get("lights") or ())
    body, why = round_puzzle(dict.fromkeys(rings, ("?", None)), {k: v for k, v in grid.items() if k != "crossings"})
    if why:
        return None, why
    squares = {e.get("label") or str(e["number"]): {(c["x"], c["y"]) for c in
               e.get("cells") or ({"x": e["position"]["x"] + (i if e["direction"] == "across" else 0),
                                   "y": e["position"]["y"] + (i if e["direction"] == "down" else 0)} for i in range(e["length"]))}
               for e in body["entries"]}
    for name, (text, _) in clues.items():
        if not (pair := CROSSING.fullmatch(name)) or not squares.get(pair[1], set()) & squares.get(pair[2], set()) or not text:
            return None, f"held: clue {name} is of no two lights that cross"
    # The radii's numbers are printed outside the rim, over their own segments, and in no square.
    entries = [{**e, **({"label": str(e["number"])} if e["direction"] == "down" else {}), "clue": {"lines": []}} for e in body["entries"]]
    labels = [["" if name.isdigit() else name for name in row] for row in body["squareLabels"]]
    cols = body["dimensions"]["cols"]
    rim = drawn_art.Grid(body, ()).hole + body["dimensions"]["rows"] + 0.45
    turns = [(n + 0.5) * 2 * math.pi / cols for n in range(cols)]
    drawn = [{"words": str(n + 1), "at": [round(rim * math.sin(a), 2), round(-rim * math.cos(a), 2)], "size": 0.5}
             for n, a in enumerate(turns)]
    lines = [{"label": name, "noAnswer": True, "clue": {"text": text}} for name, (text, _) in clues.items()]
    return {**body, "numeric": True, "looseClues": True, "squareLabels": labels, "drawn": drawn, "entries": entries,
            "offGrid": lines}, None


def round_puzzle(clues, grid):
    """(the attributes and entries of a page with a round grid, None), or (None, why it is held). The segments are
    numbered clockwise from the top, and a clue is the radius from the segment of its number unless the reading places
    it."""
    if grid.get("spread"):
        return spread_round(clues, grid)
    if grid.get("crossings"):
        return crossing_round(clues, grid)
    numbered_ring = grid.get("numberRing")
    if numbered_ring:
        if {"pairs", "lights", "black", "numbers", "inner"} & set(grid) or grid["rings"][:1] != grid["rings"][1:2] \
                or any((grid.get(k) or {}).get("0") for k in ("bars", "marked", "circled", "cut")) or 0 in (grid.get("unclued") or ()):
            return None, "held: a ring for the clues' numbers has nothing in it, and a radius under each of its squares"
        grid = without_number_ring(grid)
    rings, turned = grid["rings"], grid.get("turned") or [0] * len(grid["rings"])
    cols, rows = rings[0], len(rings)
    looser = grid.get("looseRings") or []
    inserted = grid.get("inserted") or 0
    unplaced = {k: c for k, c in clues.items() if (k.isdigit() and int(k) <= inserted if inserted else k.startswith("unnumbered-"))} if looser else {}
    if inserted and (not looser or "headings" in grid or set(unplaced) != {str(n + 1) for n in range(inserted)} or None in unplaced.values()):
        return None, "held: `inserted` is how many clues, from 1, are for the words of `looseRings`, under no headings"
    clues = {k: c for k, c in clues.items() if k not in unplaced}
    opened = {int(y): head for y, head in (grid.get("openRings") or {}).items()}
    ringed = {(int(m[1]) - 1, int(m[2])): clues.pop(k) for k in list(clues) if opened and (m := re.fullmatch(r"ring(\d+)-(\d+)", k))}
    if opened:
        if looser or {"pairs", "numberRing", "numbers"} & set(grid) or {y for y, _ in ringed} != set(opened) or None in ringed.values() \
                or any(not 0 <= y < rows or any(str(y) in (grid.get(k) or {}) for k in ("bars", "cut")) or y in (grid.get("unclued") or ()) for y in opened):
            return None, "held: `openRings` are unbarred rings with a heading each, and clues typed ring<n>-<sector>"
        for y in opened:
            said = [(sector, sum(enumeration.counts(count or ""))) for (at, sector), (_, count) in ringed.items() if at == y]
            if sum(n for _, n in said) != rings[y] or not all(n and 1 <= sector <= cols for sector, n in said):
                return None, f"held: the words clued in ring {y + 1} do not fill its {rings[y]} squares"
    ring_clues, said_round = {int(y): ring for y, ring in (grid.get("ringClues") or {}).items()}, {}
    for y, ring in ring_clues.items():
        if opened or looser or {"pairs", "numberRing", "numbers"} & set(grid) or not 0 <= y < rows or y in (grid.get("unclued") or ()) \
                or not ring["clues"] or any(clues.get(k) is None for k in ring["clues"]):
            return None, f"held: `ringClues` are the clues typed for the words round a ring, and ring {y} has none such"
        said_round[y] = [(label, clues.pop(k)) for k, label in ring["clues"].items()]
    if looser and (not unplaced or {"pairs", "numberRing", "numbers"} & set(grid) or not inserted and len(grid.get("headings") or ()) != 2):
        return None, "held: `looseRings` are for clues with no number, under the second of two `headings`, beside numbered radii"
    if any(cols % n for n in rings):
        return None, f"held: rings {rings} do not share the segments of the outer one"
    wide = [cols // n for n in rings]
    if len(turned) != rows or any(not 0 <= t < w for t, w in zip(turned, wide)):
        return None, f"held: turned {turned} does not say for each ring how many outer segments past the top its first line stands"
    shape = {"shape": "round", **({"rings": rings} if set(wide) != {1} else {}), **({"turned": turned} if any(turned) else {}),
             **({"numberRing": True} if numbered_ring else {}), **{key: grid[key] for key in ("sides", "centre", "sectors", "wraps", "spiral") if key in grid}}
    if "cut" in grid:
        shape["halved"] = [[n - 1, int(y)] for y, at in sorted(grid["cut"].items()) for n in at]
        if why := number_rings.halved_faults(shape, cols):
            return None, f"held: {why[0]}"
    squares = [number_rings.ring_squares(shape, cols, y) for y in range(rows)]

    def begins(x, y):
        return 0 <= x < cols and 0 <= y < rows and number_rings.held(shape, cols, x, y) == x
    black = {int(y): set(at) for y, at in (grid.get("black") or {}).items()}
    if bad := [(y, n) for y, at in black.items() for n in at if not begins(n - 1, y)]:
        return None, f"held: no square of ring {bad[0][0]} begins at segment {bad[0][1]}"
    wraps = grid.get("wraps")
    if "spiral" in grid and ("numbers" not in grid or set(wide) != {1} or black or {"turned", "cut", "sides", "wraps", "sectors"} & set(grid)
                             or any(isinstance(k, int) for k in grid.get("unclued") or ())):
        return None, "held: a `spiral` is barred, its rings of as many squares each, and its unclued lights are named"
    if wraps and ("lights" not in grid or not {"pairs", "numberRing", "numbers", "groups", "black"}.isdisjoint(grid) or set(wide) != {1}):
        return None, "held: `wraps` is for `lights` the reading states, over rings of as many squares each"
    # the reading states every light where the page has words of other numbers beside radii that share a name, and where no clue has a number
    stated = "lights" in grid and ("groups" in grid or inserted or not any(k[:1].isdigit() for k in [*clues, *map(str, grid.get("unclued") or ())]))
    placed = {} if wraps or stated else {str(x + 1): [x, 0, "down", rows] for x in range(cols) if x + 1 not in black.get(0, ())}
    placed |= grid.get("lights") or {}
    # Where the radii wrap, the words that fill a ring one after another are named by their place in it, which no square has printed.
    shared = {str(n) for _, at, _ in grid.get("groups") or () for n in at} if "sectors" in grid else set()   # radii known by their sector alone
    printed = {(x, y): k.split("-")[0] for k, (x, y, _, _) in placed.items() if k not in shared and (not wraps or NUMBERED.fullmatch(k))}
    # radii the page clues a few together, saying of none which clue is its own: the label, their first segments, their clues
    grouped = [(label, {str(n): placed.pop(str(n), None) for n in at}, [clues.pop(k, None) for k in keys]) for label, at, keys in grid.get("groups") or ()]
    if bad := [label for label, at, said in grouped if None in at.values() or None in said or not 0 < len(said) <= len(at)]:
        return None, f"held: group {bad[0]} is not clues for some of its own radii"
    loose, barred = numbered_ring or grid.get("pairs"), "numbers" in grid
    if loose and {"lights", "groups"} & set(grid):
        return None, "held: the lights of a page whose clues are for one of several are its whole radii"
    blank = {k for k in grid.get("unclued") or () if isinstance(k, str)}   # lights the page prints no clue for
    if blank & {k for k, c in clues.items() if c}:
        return None, f"held: a clue is typed for a light the reading has unclued: {sorted(blank & set(clues))}"
    clues = {k: c for k, c in clues.items() if k not in blank}
    if not loose and not barred and (odd := (set(clues) | blank) ^ set(placed)):
        return None, f"held: the clues and the lights of the grid are not the same: {sorted(odd)}"
    clues |= dict.fromkeys(blank)
    linked, ids = grid.get("linked") or {}, {}
    if bad := [k for k, rest in linked.items() for n in (k, *rest) if loose or grouped or n not in placed
                              or (n == k) != (clues[n] is not None and not clues[n][0].startswith("See "))]:
        return None, f"held: {bad[0]} is not one answer over lights of its own, clued at the first alone"
    for first, rest in linked.items():
        clues |= {n: clues[n] or (f"See {first}", None) for n in rest}
    bars, inner = [["."] * cols for _ in rings], grid.get("inner") or {}
    for y, at in (grid.get("bars") or {}).items():
        for number in at:
            if not begins(number - 1, int(y)):
                return None, f"held: no square of ring {y} begins at segment {number}"
            over = "spiral" in grid and number == 1   # its left side is the last square of the ring outside it
            if over and y == "0":
                return None, "held: a bar before the first square of a `spiral`"
            bars[int(y) - over][number_rings.round_from(shape, cols, number - 1, int(y), -1)] = "r"
    for y, at in inner.items():
        for number in at:
            if not begins(number - 1, int(y)) or int(y) == rows - 1:
                return None, f"held: ring {y}, segment {number}: no square with another inside it begins there"
            bars[int(y)][number - 1] = "+" if bars[int(y)][number - 1] == "r" else "b"
    bars = ["".join(row) for row in bars]
    if barred:
        placed, printed, why = barred_round(grid, bars, shape, black)
        if why:
            return None, why
        if odd := (set(clues) | blank) ^ set(placed):
            return None, f"held: the clues and the lights the bars make are not the same: {sorted(odd)}"
    entries, wordless, labels = [], [], [[""] * cols for _ in range(rows)]
    lists = grid.get("lists")   # the page's own lists, each numbered from 1: [[heading, [light, ...]], ...]
    for (x, y), k in printed.items():
        labels[y][x] = "" if numbered_ring else re.sub(r"\D", "", k) if lists else k
    # a light the page names by a letter is numbered after the last that has a number, and its name is its label
    lettered = {k: i for i, k in enumerate((k for k in placed if not NUMBERED.fullmatch(k)), 1 + max((int(k.split("-")[0]) for k in placed if NUMBERED.fullmatch(k)), default=0))}
    for k in sorted(placed, key=lambda k: [lettered[k]] if k in lettered else [int(n) for n in k.split("-")]):
        x, y, way, length = placed[k]
        cells = ([{"x": x, "y": (y + (i if length > 0 else -i)) % rows} for i in range(abs(length))] if way == "down" and wraps
                 else [{"x": number_rings.held(shape, cols, x, v), "y": v} for v in (range(y, y + length) if length > 0 else range(y, y + length, -1))] if way == "down"
                 else [{"x": (x + i) % cols, "y": y + (x + i) // cols} for i in range(length)] if "spiral" in shape
                 else [{"x": number_rings.round_from(shape, cols, x, y, i if length > 0 else -i), "y": y} for i in range(abs(length))])   # below 0, anticlockwise
        plain = all(c == ({"x": x, "y": y + i} if way == "down" else {"x": x + i, "y": y}) for i, c in enumerate(cells))
        if not loose and clues[k] is None:
            wordless.append({"cells": cells})
            continue
        text, count = ("", None) if loose else clues[k]
        ids[k] = f"{lettered.get(k) or int(k.split('-')[0])}-{way}"
        entries.append({"number": lettered.get(k) or int(k.split("-")[0]), **({"label": k} if k in lettered else {}), "direction": way, "position": {"x": x, "y": y}, "length": abs(length),
                        **({} if plain else {"cells": cells}),
                        "clue": {"text": text, **({"enumeration": count} if count else {})}, "solution": None})
    by_id = {f"{e['number']}-{e['direction']}": e for e in entries}
    for first, rest in linked.items():
        by_id[ids[first]]["group"] = [ids[n] for n in (first, *rest)]
    lines = []
    if loose:
        entries, lines, why = loose_radii(clues, entries, grid.get("pairs"))
        if why:
            return None, why
    if grouped:
        last = max([e["number"] for e in entries] + [int(k) for k in printed.values() if k.isdigit()], default=0)
        for label, at, said in grouped:
            ids = [f"{last + i}-down" for i in range(1, len(at) + 1)]
            for i, (x, y, _, length) in enumerate(at.values(), last + 1):
                squares = [{"x": number_rings.held(shape, cols, x, y + j), "y": y + j} for j in range(length)]
                entries.append({"number": i, "direction": "down", "unnumbered": True, "position": {"x": x, "y": y}, "length": length,
                                **({} if all(c["x"] == x for c in squares) else {"cells": squares}), "clue": {"lines": []}, "solution": None})
            last += len(at)
            lines += [{"label": label, **({"among": ids} if len(said) == len(at) else {}),
                       "clue": {"text": text, **({"enumeration": count} if count else {})}} for text, count in said]
        loose = True
    marked = []
    for y, at in (grid.get("marked") or {}).items():
        for number, text in at.items():
            if not begins(int(number) - 1, int(y)):
                return None, f"held: no square of ring {y} begins at segment {number}"
            marked.append({"x": int(number) - 1, "y": int(y), **({"text": text} if text else {})})
    for y, at in (grid.get("circled") or {}).items():
        for number in at:
            if not begins(number - 1, int(y)):
                return None, f"held: no square of ring {y} begins at segment {number}"
            mark = next((m for m in marked if (m["x"], m["y"]) == (number - 1, int(y))), None)
            if not mark:
                marked.append(mark := {"x": number - 1, "y": int(y)})
            mark["circle"] = True
    for y, at in (grid.get("shaded") or {}).items():
        for number in at:
            if not begins(number - 1, int(y)):
                return None, f"held: no square of ring {y} begins at segment {number}"
            mark = next((m for m in marked if (m["x"], m["y"]) == (number - 1, int(y))), None)
            if not mark:
                marked.append(mark := {"x": number - 1, "y": int(y)})
            mark["shaded"] = True
    # a one-letter word between two bars is no light of its own (a lone square is one the page boxes in)
    unclued = wordless + [light for y in grid.get("unclued") or () if isinstance(y, int)
                          for light in ring_lights(bars[y], y, squares[y], black.get(y, ())) if len(light["cells"]) > 1]
    if looser:
        free = [light["cells"] for y in looser for light in ring_lights(bars[y], y, squares[y], black.get(y, ()))]
        counts = sorted(((enumeration.worded(c[0]) or [0])[0] or sum(enumeration.counts(c[1] or ""))) + bool(inserted) for c in unplaced.values() if c)
        if counts != sorted(map(len, free)):
            return None, f"held: the clues with no number are {counts} letters long, and the words between the bars {sorted(map(len, free))}"
        last = max(e["number"] for e in entries)
        entries += [{"number": last + i, "direction": "across", "unnumbered": True, "position": cells[0], "length": len(cells),
                     # a word that does not go over the join is the plain run, which the file leaves unsaid
                     **({} if all(d["x"] == c["x"] + 1 for c, d in zip(cells, cells[1:])) else {"cells": cells}),
                     "clue": {"lines": []}, "solution": None}
                    for i, cells in enumerate(sorted(free, key=lambda cells: (cells[0]["y"], cells[0]["x"])), 1)]
        lines = [{**({"label": k} if inserted else {}), "clue": {"text": text, "enumeration": count}}
                 for k, (text, count) in sorted(unplaced.items(), key=lambda kv: int(kv[0].split("-")[-1]))]
        if not inserted:
            lines[0] = {"heading": grid["headings"][1], **lines[0]}
        loose = True
    if opened:  # a ring of clued words, each said to begin in a sector: one open chain, its clues lines of their own
        last = max(e["number"] for e in entries)
        for i, y in enumerate(sorted(opened), 1):
            own = sorted((sector, clue) for (at, sector), clue in ringed.items() if at == y)
            lines += [{**({} if j else {"heading": opened[y]}), "label": str(sector), "clue": {"text": text, "enumeration": count}}
                      for j, (sector, (text, count)) in enumerate(own)]
            entries.append({"number": last + i, "direction": "across", "unnumbered": True, "chain": "open",
                            "position": {"x": turned[y], "y": y}, "length": rings[y], "clue": {"lines": []}, "solution": None})
        loose = True
    if ring_clues:  # the words round a ring, clued with no word of where each begins: one open chain, its clues lines of their own
        last = max((e["number"] for e in entries), default=0)
        for i, y in enumerate(sorted(ring_clues), 1):
            lines += [{**({"heading": ring_clues[y]["heading"]} if not j and ring_clues[y].get("heading") else {}), **({"label": label} if label else {}),
                       "clue": {"text": text, **({"enumeration": count} if count else {})}}
                      for j, (label, (text, count)) in enumerate(said_round[y])]
            entries.append({"number": last + i, "direction": "across", "unnumbered": True, "chain": "open",
                            "position": {"x": turned[y], "y": y}, "length": len(squares[y]),
                            **({"cells": [{"x": x, "y": y} for x in squares[y]]} if wide[y] > 1 else {}),
                            "clue": {"lines": []}, "solution": None})
        loose = True
    given = grid.get("headings") or ()   # by their ways where the page has those that go in first
    headed = {} if looser else given if isinstance(given, dict) else dict(zip(("across", "down"), given))
    groups_ = [{"heading": head, "lights": [f"{e['number']}-{way}" for e in entries if e["direction"] == way]} for way, head in headed.items()]
    if headed and (len(headed) != 2 or loose or not all(g["lights"] for g in groups_)):
        return None, "held: `headings` are two, over the lights that go round and those that go in"
    if lists:   # every light says its number in its own list, which begins again at 1
        if headed or grouped or sorted(k for _, at in lists for k in at) != sorted(ids):
            return None, "held: `lists` are the page's own lists, each light in one of them once"
        by_id = {f"{e['number']}-{e['direction']}": e for e in entries}
        for k, i in ids.items():
            by_id[i]["label"] = re.search(r"\d+", k)[0]
            if k in grid.get("starred", ()):
                by_id[i]["clue"]["text"] = "*" + by_id[i]["clue"]["text"]
        groups_ = [{"heading": head, **({"renumbered": True} if i else {}), "lights": [ids[k] for k in at]}
                   for i, (head, at) in enumerate(lists)]
    return {"dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line",
            "board": shape, **({"looseClues": True} if loose else {}),
            **({"bars": bars} if grid.get("bars") or inner else {}), "squareLabels": labels, "entries": entries,
            **({"offGrid": lines} if loose else {}), **({"clueGroups": groups_} if headed or lists else {}),
            **({"drawn": [{"points": [at]} for at in grid["dots"]]} if grid.get("dots") else {}),
            **({"unclued": unclued} if unclued else {}),
            **({"marked": sorted(marked, key=lambda m: (m["y"], m["x"]))} if marked else {})}, None
