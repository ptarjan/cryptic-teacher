"""Pages whose clue lines name squares by the numbers printed in them (`offGrid` `cells`), a number standing in any square and not
just where a light starts.

Tracer's word squares (Listeners 916, 997): "The position of a word, or of a diagonal, in the diagram is indicated by two numbers
(showing the beginning and the end ...) separated by a hyphen". "[1-4] =1-25=34" is one word, in row 1-4 and in column 1-25
(`bothWays`), and the squares those words make are the thick-barred ones, so the lights cross the bars where two squares share a
corner. "[1-11]" is a whole row of three words, "[4-25]" a diagonal.

Fez's one word square (1064, 1236): "[6A] = AE = 2D" is a word both ways, and "[4-7-10-2-1]" five squares the preamble lists.

A.E.S.'s names (1007): "92 18 154 ... Assassinated by Italian Fascists. (9)", whose letters go "in the appropriate squares as
indicated by the preceding numerals", over the lights, of which only those with an anagram have a clue.

Septem's nine squares (1004) each print one letter, and have one clue for the ten letters of half the square (`blocks_of`).

The page says the squares, so they are worked out where it is filed (`puzzle_of`) and held to the same words after (`run_of`,
`faults`)."""
import re
from collections import Counter

import grid_parts
import lettered
import unclued_counts
import word_squares

#: The preamble's words for a name of a word or a diagonal by the numbers in its two end squares.
TWO_ENDS = re.compile(r"\bindicated by two numbers \(showing the beginning and the end of the word or (?:of the )?diagonal\) separated by a hyphen", re.I)
#: The same for squares it lists, in the order their letters are read, and for a line of squares from one number to another.
LISTED = re.compile(r"\ba clue is given for the squares numbered ((?:\d+(?:,\s*|\s+and\s+)?)+)", re.I)
FORMS_TOO = re.compile(r"\b(\d+) to (\d+) also forms a word\b", re.I)
#: The same for squares whose numbers open each clue.
OPENING = re.compile(r"\bput in the appropriate squares as indicated by the preceding numerals\b", re.I)
NUMERALS = re.compile(r"((?:\d+\s+)+\d+)\.\s")
ENDS = re.compile(r"(\d+)-(\d+)")
BOTH = re.compile(r"=\s*(\d+)-(\d+)\s*=")
ONE_WAY, OTHER_WAY = re.compile(r"(\d+)A"), re.compile(r"=\s*(\d+)D\s*$")
NAMED_LIGHT = re.compile(r"No\.\s*(\d+)\s+(Horizontal|Vertical|,,)", re.I)


def joined(text):
    return " ".join(str(text or "").split())


def plain(label):
    return re.sub(r"[\u2013\u2014]", "-", joined(label))


def said(preamble):
    """Which of the three pages `preamble` is of: "ends", "single" or "opening"; or None."""
    text = joined(preamble)
    if TWO_ENDS.search(text) and unclued_counts.word_squares(text):
        return "ends"
    return "single" if unclued_counts.SINGLE_SQUARE.search(text) and LISTED.search(text) else "opening" if OPENING.search(text) else None


def straight(a, b):
    """The squares from `a` to `b` ((y, x)) along a row, a column or a diagonal, or None."""
    dy, dx = b[0] - a[0], b[1] - a[1]
    n = max(abs(dy), abs(dx))
    if not n or {abs(dy), abs(dx)} - {0, n}:
        return None
    return [(a[0] + dy // n * k, a[1] + dx // n * k) for k in range(n + 1)]


def run_of(preamble, at, line):
    """The squares [(y, x)] that the clue `line` names by the numbers printed in them (`at`, {number: (y, x)}), by what the `preamble`
    says its numbers are; or None where it names none so."""
    text, label, form = joined(preamble), plain(line.get("label")), said(preamble)
    clue = joined((line.get("clue") or {}).get("text"))
    run = None
    if form == "ends":
        run = None if BOTH.match(clue) else ENDS.fullmatch(label)
    elif form == "single":
        if run := re.fullmatch(r"(\d+) to (\d+)", label):
            run = run if run.groups() in [m.groups() for m in FORMS_TOO.finditer(text)] else None
        elif re.fullmatch(r"\d+(?:(?:-|, )\d+)+", label) and re.findall(r"\d+", label) in [re.findall(r"\d+", m[1]) for m in LISTED.finditer(text)]:
            squares = [at.get(int(n)) for n in re.findall(r"\d+", label)]
            return squares if all(squares) else None
    elif form == "opening" and (found := NUMERALS.match(clue)):
        squares = [at.get(int(n)) for n in found[1].split()]
        return squares if all(squares) else None
    ends = run and [at.get(int(n)) for n in run.groups()]
    return straight(*ends) if ends and all(ends) else None


def words_of(rows, at, lines, form):
    """([(x, y, size, [(number across, number down) of its words, top to bottom])], None), the word squares that the lines with
    `bothWays` make by their own numbers on the .grid `rows`, or (None, why)."""
    found = {}
    for line in lines:
        label, clue = plain(line.get("label")), joined(line["clue"]["text"])
        if form == "ends":
            one, two = ENDS.fullmatch(label), BOTH.match(clue)
            runs = [straight(*ends) if all(ends := [at.get(int(n)) for n in m.groups()]) else None for m in (one, two)] if one and two else [None, None]
        else:
            one, two = ONE_WAY.fullmatch(label), OTHER_WAY.search(clue)
            starts = [at.get(int(m[1])) for m in (one, two)] if one and two else [None, None]
            runs = [[(y, k) for k in range(x, len(rows[0]))] if way else [(k, x) for k in range(y, len(rows))] for way, (y, x) in zip((1, 0), starts)] \
                if all(starts) else [None, None]
        if not all(runs) or len({y for y, _ in runs[0]}) > 1 or len({x for _, x in runs[1]}) > 1 or len(runs[0]) != len(runs[1]):
            return None, f"[{label}] is not one word along a row and down a column"
        (ay, ax), (dy, dx) = runs[0][0], runs[1][0]
        if ay - dy != dx - ax:
            return None, f"[{label}]: its row and its column are not one word's of a square"
        found.setdefault((dy, ax, len(runs[0])), {})[ay - dy] = (int(one[1]), int(two[1]))
    if bad := [square for square, words in found.items() if sorted(words) != list(range(square[2]))]:
        return None, f"the words at {[(y + 1, x + 1) for y, x, _ in bad]} are not each of a word square's, once"
    return [(x, y, n, [words[i] for i in range(n)]) for (y, x, n), words in sorted(found.items())], None


def laid(rows, at, lines, preamble):
    """(the word squares (words_of) the page has, None), or (None, why they are not those its preamble and its bars make)."""
    form = said(preamble)
    squares, why = words_of(rows, at, lines, form)
    if why:
        return None, why
    want = {n: many // n for n, many in unclued_counts.word_squares(preamble).items()} if form == "ends" else {len(rows): 1}
    if Counter(n for _, _, n, _ in squares) != Counter(want) or sum(len(words) for *_, words in squares) != len(lines):
        return None, "the word squares are not as many of each size as the preamble says"
    if {(v, u) for x, y, n, _ in squares for v in range(y, y + n) for u in range(x, x + n)} != {(y, x) for y, row in enumerate(rows) for x in range(len(row))}:
        return None, "the word squares do not cover the grid"
    return (squares, None) if word_squares.outlines(squares, rows) == [*rows] else (None, "the thick bars are not the word squares' outlines")


def entries_of(squares, lines, form):
    """The lights of the word squares, each under the number printed in its first square, with the line that is its clue."""
    line_of = {int(plain(line["label"]).split("-")[0].rstrip("A")): k for k, line in enumerate(lines, 1) if line.get("bothWays")}
    lights = [(way, number, x + (way == "down") * i, y + (way == "across") * i, n, line_of[pair[0]])
              for x, y, n, words in squares for i, pair in enumerate(words) for way, number in zip(("across", "down"), pair)]
    return [{"number": number, "direction": way, "position": {"x": x, "y": y}, "length": n, "clue": {"lines": [k]}, "solution": None}
            for way, number, x, y, n, k in sorted(lights)]


def puzzle_of(built, rows, lines, numbers, preamble):
    """(the unsolved puzzle, None) of such a page, or (None, why). `built`: the puzzle of its grid under the grid's own numbers;
    `lines`: its clue lines; `numbers`: {(y, x): number} as printed."""
    at, form = {n: square for square, n in numbers.items()}, said(preamble)
    if len(at) < len(numbers):
        return None, "a number is printed in two squares"
    out, way = [], None
    for line in lines:
        run = run_of(preamble, at, line)
        if run:
            line = {**line, "cells": [{"x": x, "y": y} for y, x in run]}
        elif form != "opening":
            line = {**{k: v for k, v in line.items() if k != "clue"}, "bothWays": True, "clue": line["clue"]}
        elif name := NAMED_LIGHT.fullmatch(joined(line.get("label"))):
            way = way if name[2] == ",," else "across" if name[2].lower() == "horizontal" else "down"
            line = {**line, "lights": [[f"{name[1]}-{way}"]]}
        else:
            return None, f"[{line.get('label')}] names no light and no squares"
        out.append(line)
    if form == "opening":
        entries = []
        for e in built["entries"]:
            number = numbers.get((e["position"]["y"], e["position"]["x"]))
            if not number:
                return None, f"no number is printed where {e['number']}-{e['direction']} starts"
            mine = [k for k, line in enumerate(out, 1) if line.get("lights") == [[f"{number}-{e['direction']}"]]]
            entries.append({**e, "number": number, "clue": {"lines": mine}})
        if sum(len(e["clue"]["lines"]) for e in entries) != sum("lights" in line for line in out):
            return None, "a line names a light the grid has not"
        extra = {}
    else:
        squares, why = laid(rows, at, [line for line in out if line.get("bothWays")], preamble)
        if why:
            return None, why
        entries = entries_of(squares, out, form)
        extra = {"lightPaths": "line", "lightsCrossBars": True, "sharedLights": True} if form == "ends" else {}
    entries.sort(key=lambda e: (e["direction"], e["number"]))
    return {**{k: v for k, v in built.items() if k not in ("unnumberedRuns", "unclued")}, **extra, "entries": entries, "looseClues": True,
            "squareLabels": [[str(numbers.get((y, x), "")) for x in range(len(row))] for y, row in enumerate(rows)], "offGrid": out}, None


def places(puzzle):
    """{number: (y, x)} of the numbers printed in the puzzle's squares."""
    return {int(name): (y, x) for y, row in enumerate(puzzle.get("squareLabels") or ()) for x, name in enumerate(row) if name.isdigit()}


def faults(puzzle, rows):
    """What is wrong with a `lightsCrossBars` puzzle of word squares named by two numbers, whose .grid is `rows`."""
    lines = puzzle.get("offGrid") or []
    squares, why = laid(rows, places(puzzle), [line for line in lines if line.get("bothWays")], puzzle.get("preamble"))
    place = lambda e: (e["direction"], e["number"], e["position"]["x"], e["position"]["y"], e["length"], "cells" in e)
    if not why and sorted(map(place, puzzle["entries"])) != sorted(map(place, entries_of(squares, lines, "ends"))):
        why = "the lights are not the rows and the columns of the word squares"
    return [f"word squares: {why}"] if why else []


#: A page whose word squares stand apart, each named by the letter in its corner, with one clue for the whole square (Listener 1004).
A_CLUE_EACH = re.compile(r"\bThe\s+clues\s+give\s+\w+\s+letters\s+from\s+each\s+word[\s-]square\b", re.IGNORECASE)


def by_letters(preamble):
    """The builder of a page whose letters each name more lights than one, as its preamble says, or None."""
    text = joined(preamble)
    return each_way_of if lettered.EACH_WAY.search(text) else blocks_of if A_CLUE_EACH.search(text) and unclued_counts.word_squares(text) else None


def each_way_of(built, rows, lines, numbers, preamble):
    """(the unsolved puzzle, None) of a page each of whose clues is an across clue and a down clue side by side (Listener 4260), or
    (None, why): the letter it goes by is in the first square of one light each way, in two squares or in one. `built` and `numbers`
    as for blocks_of."""
    lights = {}
    for e in built["entries"]:
        name = numbers.get((e["position"]["y"], e["position"]["x"]))
        if not name or e["direction"] in lights.setdefault(name, {}):
            return None, f"the {e['direction']} light at row {e['position']['y'] + 1}, column {e['position']['x'] + 1} has " + (f"the letter {name} of another" if name else "no letter")
        lights[name][e["direction"]] = e
    names = [line.get("label", "").strip("[]()").upper() for line in lines]
    if odd := sorted({*numbers.values()} ^ {*lights}) or sorted(name for name, pair in lights.items() if len(pair) < 2 or len({e["length"] for e in pair.values()}) > 1):
        return None, f"the letter {odd[0]} is not of one light each way, both as long"
    if sorted(names) != sorted(lights):
        return None, "the clues' letters are not those the squares print, each once"
    entries = [{**e, "label": name, "clue": {"lines": [names.index(name) + 1]}} for name, pair in lights.items() for e in pair.values()]
    twice = [name for name, n in Counter(numbers.values()).items() if n > 1]
    return {**{k: v for k, v in built.items() if k != "unclued"}, "looseClues": True, **({"repeatedLetters": sorted(twice)} if twice else {}),
            "squareLabels": [[numbers.get((y, x), "") for x in range(len(row))] for y, row in enumerate(rows)],
            "entries": sorted(entries, key=lambda e: (e["direction"], e["number"])),
            "offGrid": [{**line, "answers": 2, "lights": [[f"{lights[name][way]['number']}-{way}"] for way in ("across", "down")]}
                        for name, line in zip(names, lines)]}, None


def blocks_of(built, rows, lines, numbers, preamble):
    """(the unsolved puzzle, None) of a page of lettered word squares, or (None, why): each square is one of its `numberedParts`, which
    prints one letter and no other name, and each clue line goes by that letter and has no answer of its own. `built` as for
    puzzle_of; `numbers`: {(y, x): letter}."""
    words = unclued_counts.word_squares(preamble)
    lights = {(e["number"], e["direction"]): [(e["position"]["y"] + i * (e["direction"] == "down"), e["position"]["x"] + i * (e["direction"] == "across"))
                                              for i in range(e["length"])] for e in built["entries"]}
    sizes = {len(cells) for cells in lights.values()}
    if len(sizes) != 1 or sizes != set(words):
        return None, "the bars do not cut the grid into word squares of the size the preamble counts"
    size = sizes.pop()
    starts = {way: {cells[0] for (_, w), cells in lights.items() if w == way} for way in ("across", "down")}
    made = {way: {(y + i * (way == "across"), x + i * (way == "down")) for y, x in numbers for i in range(size)} for way in ("across", "down")}
    if starts != made or len(numbers) * size != words[size]:
        return None, "the letters do not each stand in the corner of a word square of their own"
    names = [line.get("label", "").strip("[]()").upper() for line in lines]
    if len({*numbers.values()}) < len(numbers) or sorted(names) != sorted(numbers.values()):
        return None, "the clues' letters are not those the squares print, each once"
    puzzle = {**{k: v for k, v in built.items() if k != "unclued"}, "looseClues": True,
              "squareLabels": [[numbers.get((y, x), "") for x in range(len(row))] for y, row in enumerate(rows)],
              "numberedParts": [{"name": name, "x": x, "y": y, "cols": size, "rows": size, "prints": "squares"} for (y, x), name in sorted(numbers.items())],
              "offGrid": [{**line, "noAnswer": True} for line in lines]}
    called = grid_parts.labels(puzzle, lights)
    puzzle["entries"] = [{**{k: v for k, v in e.items() if k != "clue"}, "label": called[e["direction"], (e["position"]["y"], e["position"]["x"])],
                          "clue": {"lines": []}} for e in built["entries"]]
    return puzzle, None
