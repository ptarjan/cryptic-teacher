"""A page whose down lights jump between rows and whose across lights run on from row to row (Listener 2266, a firework display):
"Down lights appear in jumping-cracker form. The first line of each couplet contains three clues ... The sixteen unclued across lights".

Above each couplet the page prints three lists, "3, 15, 12, 4, 9, 1 (6)": the rows, by the numbers at the left edge, that a light
of the couplet's column takes its letters from, in order. A column is known by its couplet's label, printed below it. The first line of
the couplet clues the three lights and does not say which of its clues is whose, so it is a clue line of three answers that names them; the
second hides jumbles of the same answers and has none of its own. The across lights are one walk through the grid in reading order, the
last square before the first, cut at every bar at a square's right edge. A bar may stand on the right-hand frame, which a grid's own
bars cannot say: `frameBars` holds its row. A wrong page is refused: each column's lists have to use every row once and keep
their counts, and the bars have to cut as many lights as the preamble counts."""
import re
from collections import Counter

import passage_lights
from unclued_counts import number

SAYS = re.compile(r"\bDown lights appear in jumping-cracker form\. The first line of each couplet contains three clues\b.*?"
                  r"\bThe (\w+) unclued across lights\b")
LABEL = re.compile(r"\[([^\]\s]+)\]")
LIST = re.compile(r"\s*(\d+(?:, ?\d+)+) ?\((\d+)\)")


def said(preamble):
    """How many across lights the preamble of such a page counts, or None."""
    found = SAYS.search(" ".join((preamble or "").split()))
    return found and number(found.group(1))


def couplets(text):
    """([(label, ((rows, count) of each list), [verse lines])], None) of a reader's .loose file, or (None, why)."""
    import dashes
    import quotes
    text = "\n".join(re.sub(r"^[-=] ", "", line.strip()) for line in text.splitlines())
    lead, *parts = LABEL.split(text)
    if lead.strip() or not parts:
        return None, "a couplet with no [label]"
    out = []
    for label, body in zip(parts[::2], parts[1::2], strict=True):
        lists = []
        while found := LIST.match(body):
            lists.append((tuple(map(int, found.group(1).split(","))), int(found.group(2))))
            body = body[found.end():]
        out.append((label, tuple(lists), [dashes.normal(quotes.straight(" ".join(line.split())))
                                          for line in re.split(r"\n| / ", body) if line.strip()]))
    return out, None


def agreed(typings):
    """(the couplets the typings ({reader: couplets}, a closer look's under "look ...") agree on, None), or (None, why). The words
    of all have to be the same but for spaces and hyphens: one that types the verse by its printed lines ends some in
    the middle of a word, and says nothing of where the couplet's own two lines part. Those are as most of the others have them."""
    if sum(not name.startswith("look ") for name in typings) < 2:
        return None, "two readers have to type the couplets"
    bare = lambda page: [(label, lists, re.sub(r"[\s\u2013\u2014-]+", "", "".join(verse))) for label, lists, verse in page]
    first = bare(next(iter(typings.values())))
    for name, page in typings.items():
        if bare(page) != first:
            return None, f"{name} types the lists or the words of a couplet otherwise"
    out = []
    for k, (label, lists, _) in enumerate(first):
        votes = Counter(tuple(page[k][2]) for page in typings.values() if len(page[k][2]) == 2).most_common(2)
        if not votes or votes[0][1] < 2 or len(votes) > 1 and votes[0][1] == votes[1][1]:
            return None, f"couplet {label}: no two lines that most of the typings have"
        out.append((label, lists, votes[0][0]))
    return out, None


def walk(rows, frame, want):
    """(the squares of each across light, None): one walk in reading order from the last square on to the first, cut at the bars
    of the .grid `rows` and of the right-hand frame at the rows `frame`, `want` lights of it; or (None, why)."""
    high, wide = len(rows), len(rows[0])
    squares = [(x, y) for y in range(high) for x in range(wide)]
    cuts = [k for k, (x, y) in enumerate(squares) if rows[y][x] == "r" or x == wide - 1 and y + 1 in frame]
    if set("".join(rows)) - set(".r") or any(row[-1] != "." for row in rows):
        return None, "the grid prints more than bars at the right of its squares"
    if len(cuts) != want:
        return None, f"the bars cut {len(cuts)} across lights and the preamble counts {want}"
    order = [squares[(cuts[-1] + 1 + k) % len(squares)] for k in range(len(squares))]
    ends = {squares[k] for k in cuts}
    runs = [[]]
    for square in order:
        runs[-1].append(square)
        if square in ends:
            runs.append([])
    return sorted(runs[:-1], key=lambda run: (run[0][1], run[0][0])), None


def laid(rows, frame, edges, page, preamble):
    """({"entries", "unclued", "offGrid"}, None) of the page whose .grid is `rows`, its `frameBars` `frame`, its `edgeLabels`
    `edges` and its couplets `page`; or (None, why)."""
    high, wide = len(rows), len(rows[0])
    bottom = (edges.get("bottom") or {}).get("labels") or []
    at = lambda squares: [{"x": x, "y": y} for x, y in squares]
    if set(edges) != {"left", "bottom"} or edges["left"].get("labels") != [str(n) for n in range(1, high + 1)] or len(bottom) != wide:
        return None, "the left edge does not number the rows or the bottom does not name the columns"
    if [label for label, *_ in page] != [name for name in bottom if name]:
        return None, "the couplets are not labelled as the columns are"
    right = (frame or {}).get("right") or []
    if set(frame or ()) - {"right"} or right != sorted(set(right)) or any(not 1 <= n <= high for n in right):
        return None, "the bars on the frame are not at rows of the grid, each once and in order"
    runs, why = walk(rows, right, said(preamble))
    if why:
        return None, why
    lights, lines = [], []
    for label, lists, verse in page:
        if len(lists) != 3 or len(verse) != 2:
            return None, f"{label}: not three lists over a couplet"
        if sorted(n for named, _ in lists for n in named) != [*range(1, high + 1)]:
            return None, f"{label}: its lists do not name every row once"
        if short := [count for named, count in lists if len(named) != count]:
            return None, f"{label}: a list does not name its {short[0]} rows"
        x, first = bottom.index(label), len(lights) + 1
        lights += [(f"{label} {', '.join(map(str, named))} ({count})", at((x, n - 1) for n in named), len(lines) + 1) for named, count in lists]
        lines += [{"label": label, "answers": 3, "lights": [[f"{n}-down"] for n in range(first, first + 3)], "clue": {"text": verse[0]}}, {"noAnswer": True, "clue": {"text": verse[1]}}]
    return {"entries": [
        {"number": n, "direction": "down", "label": label, "position": cells[0], "length": len(cells), "cells": cells,
         "clue": {"lines": [line]}, "solution": None} for n, (label, cells, line) in enumerate(lights, 1)],
        "unclued": [{"cells": at(run)} for run in runs], "offGrid": lines}, None


def puzzle_of(built, rows, frame, edges, page, preamble):
    """(the puzzle `built` (file_gale_listener.build) with these lights, None), or (None, why it is held)."""
    body, why = laid(rows, frame, edges, page, preamble)
    if why:
        return None, f"held: jumping lights: {why}"
    return {**{k: v for k, v in built.items() if k != "unnumberedRuns"}, "lightPaths": "listed", "noNumbers": True, "looseClues": True,
            "edgeLabels": edges, **({"frameBars": frame} if frame else {}), **body}, None


def read_back(puzzle):
    """The couplets a filed puzzle holds, as `couplets` has them: each list from the label of its light."""
    lists, items = {}, puzzle.get("offGrid") or []
    for e in puzzle.get("entries") or ():
        label, _, said_of = (e.get("label") or "").partition(" ")
        found = LIST.fullmatch(said_of)
        lists.setdefault(label, []).append((tuple(map(int, found.group(1).split(","))), int(found.group(2))) if found else ((), 0))
    return [(one.get("label"), tuple(lists.get(one.get("label"), ())), (one["clue"]["text"], two["clue"]["text"]))
            for one, two in zip(items[::2], items[1::2])]


def faults(puzzle, rows):
    """What is wrong with the lights of a puzzle whose preamble says they jump, `rows` its .grid; `frameBars` is no other's."""
    if not said(puzzle.get("preamble")):
        runs_on = passage_lights.said(puzzle.get("preamble"))    # the other such page, whose bars are passage_lights.faults'
        return ["frameBars is for a page whose across lights run on from row to row (jumping_lights, passage_lights)"] if "frameBars" in puzzle and not runs_on else []
    body, why = laid(rows, puzzle.get("frameBars"), puzzle.get("edgeLabels") or {}, read_back(puzzle), puzzle["preamble"])
    squares = lambda lights: [(light.get("cells"), (light.get("clue") or {}).get("lines")) for light in lights or ()]
    parted = lambda lines: [tuple(line.get(key) for key in ("label", "answers", "lights", "noAnswer")) for line in lines or ()]
    if not why and (any(squares(body[key]) != squares(puzzle.get(key)) for key in ("entries", "unclued"))
                    or parted(body["offGrid"]) != parted(puzzle.get("offGrid"))):
        why = "the lights or the clue lines are not those the lists, the bars and the preamble tell of"
    return [f"jumping lights: {why}"] if why else []
