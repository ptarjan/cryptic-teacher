"""The Alphabetical Inserts pages (`inserts`; Listeners 1172, 1232, 1330 and 1525): a barred grid that prints each letter of the
alphabet once, one in each across light, and clues only the words of three and four letters that fill the squares between those
letters, in lists that do not say where each goes. Its down lights are numbered and clued as any.

What the page prints says all of it, so the lights are worked out here once, for tools/file_typed_pages.py to file and
tools/puzzle_integrity.py to hold a puzzle to:

- each across light, as the bars have it, is an `unclued` light round its `printed` letter, its squares in the order its preamble
  says it is read;
- each short word is an `unnumbered` entry. It fills the squares between a letter and the next, or the edge, whatever bar crosses
  them; where those are more than four, a bar parts them into two words. It is read left to right, but right to left where the page
  marks its last square (`marked`); a page with no marks reads each the way of the light it is in, and its preamble names the words
  that are not."""
import collections
import re

import enumeration
import unclued_counts
from reconstruct_grid import alone, light_cells

#: The words that say the alphabet stands in the grid.
SAYS = re.compile(r"\balphabet\s+has\s+already\s+been\s+inserted\b|\bletters\s+of\s+the\s+alphabet,\s+already\s+inserted\b", re.IGNORECASE)
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_NAMES = r"((?:[A-Z],?\s+(?:and\s+)?)*[A-Z]),?\s+(?:lights?|words?)\s+(?:read|run)\s+from\s+"
#: The letters whose across lights are read right to left, or, of all but some, left to right.
BACKWARDS = re.compile(rf"\bthe\s+{_NAMES}right\s+to\s+left\b")
ALL_BUT = re.compile(rf"\bacross\s+lights\s+except\s+the\s+{_NAMES}left\s+to\s+right\b")
#: How the short words are read: by marks, or by the light each is part of.
MARKED = re.compile(r"\bmarked\s+(\*|X)(?!\w)")
WITH_LIGHT = re.compile(r"\bopposite\s+to\s+that\s+of\s+the\s+lights\s+of\s+which\s+they\s+form\s+part\b", re.IGNORECASE)
#: "13 of seven letters and 13 of eight letters", of the across lights.
OF_LETTERS = re.compile(r"\b(\w+)\s+of\s+(\w+)\s+letters\b", re.IGNORECASE)
#: The title of a list of the short words.
LIST = re.compile(r"(three|four)-letter\s+words[.:]?", re.IGNORECASE)
SIZES = {"three": 3, "four": 4}
#: What a page prints as a down clue's number where it is more than that, as a reader types it before the words: "(42U) ",
#: "(54 (R)) ", "(57-56) ".
NAMED = re.compile(r"\((\d{1,2}(?: ?[RU]| ?\([RU]\)|(?:-\d{1,2})+))\)\s*")


def backwards(preamble):
    """The set of letters whose across lights `preamble` says are read right to left, or None where it does not say."""
    said = {frozenset(re.findall(r"\b[A-Z]\b", m[1])) for form in (BACKWARDS, ALL_BUT) for m in form.finditer(preamble)}
    return set(said.pop()) if len(said) == 1 else None


def runs(rows):
    """The across runs of the grid `rows` (reconstruct_grid.light_cells' form) between bars, blocks and edges, one square alone too."""
    found = [cells for (_, way), cells in light_cells(rows).items() if way == "across"]
    found += [[(y, x)] for y, row in enumerate(rows) for x in range(len(row)) if alone(rows, y, x, "across")]
    return sorted(found)


def stretches(rows, letters):
    """The short words' squares, each left to right, in reading order: those between the squares of `letters` ({(y, x): letter}),
    blocks and edges, parted at a bar where they are more than four."""
    run_of = {cell: n for n, cells in enumerate(runs(rows)) for cell in cells}
    out = []
    for y, row in enumerate(rows):
        for open_, cells in _split(range(len(row)), lambda x: row[x] != "#" and (y, x) not in letters):
            cells = [(y, x) for x in cells]
            if open_:
                out += [cells] if len(cells) <= max(SIZES.values()) else [part for _, part in _split(cells, run_of.get)]
    return out


def _split(items, key):
    """[(key, [the neighbours that have it])] along `items`."""
    out = []
    for item in items:
        if out and out[-1][0] == key(item):
            out[-1][1].append(item)
        else:
            out.append((key(item), [item]))
    return out


def lights(rows, letters, marks, preamble):
    """((the across lights, the short words), None): the squares of each in the order it is read, the lights by their letters and
    the words in reading order; or (None, why) where the page does not say it of itself. `letters`: {(y, x): letter}, `marks`:
    {(y, x): the text printed there}."""
    text = " ".join((preamble or "").split())
    if not SAYS.search(text):
        return None, "the preamble does not say the alphabet is in the grid"
    if sorted(letters.values()) != list(ALPHABET):
        return None, "the printed letters are not the alphabet, each once"
    if (turned := backwards(text)) is None:
        return None, "the preamble does not say which across lights are read right to left"
    across, way_of = {}, {}
    for cells in runs(rows):
        held = [letters[c] for c in cells if c in letters]
        if len(held) != 1:
            return None, f"the across light at {cells[0]} holds {len(held)} printed letters, not one"
        across[held[0]] = cells[::-1] if held[0] in turned else cells
        way_of |= dict.fromkeys(cells, held[0])
    if (said := OF_LETTERS.findall(text)) and all(
            word.isdigit() or word.lower() in unclued_counts.NUMBER_WORDS for pair in said for word in pair):
        told = collections.Counter({unclued_counts.number(size): unclued_counts.number(n) for n, size in said})
        if told != (held := collections.Counter(map(len, across.values()))):
            return None, f"across lights of {dict(held)}, where the preamble has {dict(told)}"
    words = stretches(rows, letters)
    if odd := [cells for cells in words if len(cells) not in SIZES.values()]:
        return None, f"{len(odd[0])} squares for one short word at {odd[0][0]}"
    marked = {m[1] for m in MARKED.finditer(text)}
    if marked:
        if set(marks.values()) != marked:
            return None, f"the preamble reads the words marked {sorted(marked)} right to left, and the grid prints {sorted(set(marks.values()))}"
        if stray := set(marks) - {cells[-1] for cells in words}:
            return None, f"a mark at {min(stray)}, which is not the last square of a short word"
        return (across, [cells[::-1] if cells[-1] in marks else cells for cells in words]), None
    if marks or not WITH_LIGHT.search(text):
        return None, "the preamble does not say which way the short words are read"
    if odd := [cells for cells in words if len({way_of[c] for c in cells}) > 1]:
        return None, f"the short word at {odd[0][0]} is in two lights, and is said to be read the way of one"
    return (across, [cells[::-1] if way_of[cells[0]] in turned else cells for cells in words]), None


def _points(cells):
    return [{"x": x, "y": y} for y, x in cells]


def _squares(items, key):
    return {(item["y"], item["x"]): item[key] for item in items or () if key in item}


def entries(words, last):
    """The `unnumbered` entries of the short `words` (lights), numbered after `last`, the last number the page prints."""
    return [{"number": n, "direction": "across", "position": _points(cells)[0], "length": len(cells),
             **({"cells": _points(cells)} if cells[0] > cells[-1] else {}), "unnumbered": True, "clue": {"lines": []}, "solution": None}
            for n, cells in enumerate(words, last + 1)]


def list_fault(lines, words):
    """Why the clue `lines` (`offGrid`) are not a line for each of the short `words`, under the title of its size, or None."""
    size, held = None, collections.Counter()
    for line in lines:
        if "heading" in line:
            size = SIZES[m[1].lower()] if (m := LIST.fullmatch(line["heading"].strip())) else None
        if size is None:
            return "a clue line that stands under no title of three- or four-letter words"
        held[size] += 1
    if held != (fit := collections.Counter(map(len, words))):
        return f"clue lines for {dict(held)} words by size, where the grid has {dict(fit)}"
    return None


def puzzle_of(built, laid, rows, lines, numbers, preamble, printed, marked):
    """(the unsolved puzzle, None) of an Inserts page, or (None, why). `built`: the puzzle of its grid with its own numbering, whose
    date, bars and the rest are the page's; `laid`: {down light by its printed number: clue}; `numbers`: {(y, x): number} as printed;
    `printed` and `marked`: the letters and marks two readers saw."""
    found, why = lights(rows, _squares(printed, "letter"), _squares(marked, "text"), preamble)
    if why or (why := list_fault(lines, found[1])):
        return None, why
    downs = {f"{numbers.get(cells[0])}-down": cells for (_, way), cells in light_cells(rows).items() if way == "down" and cells[0] in numbers}
    named = {lid: NAMED.match(clue.get("text") or "") for lid, clue in laid.items()}
    links = {lid: [f"{n}-down" for n in re.findall(r"\d+", m[1])] for lid, m in named.items() if m}
    tails = {lid: head for head, group in links.items() for lid in group[1:]}
    if odd := sorted(lid for lid, group in links.items() if group[0] != lid):
        return None, f"the clue at {odd[0]} opens on another light's number"
    if len(downs) != len(numbers) or tails.keys() & laid.keys() or set(downs) != laid.keys() | tails.keys():
        return None, f"printed numbers {sorted(numbers.values())} are not each a down light's with a clue"
    clued = []
    for lid, cells in sorted(downs.items(), key=lambda d: int(d[0].split("-")[0])):
        clue = {k: v for k, v in laid.get(lid, {}).items() if k in ("text", "enumeration", "asPrinted") and v} or {"text": "", "noCluePrinted": True}
        label, group = "", links.get(lid, [lid])
        if m := named.get(lid):
            clue["text"], label = clue["text"][m.end():], m[1]
        if len(group) > 1 and sum(enumeration.counts(clue.get("enumeration") or "")) != sum(len(downs[g]) for g in group):
            return None, f"the clue at {lid} is not as long as its lights {group}"
        if label.endswith("U"):  # upwards, whatever the page says; an R means what the page says of it, and it is on the clue
            cells = cells[::-1]
        clued.append({"number": int(lid.split("-")[0]), "direction": "down", "position": _points(cells)[0], "length": len(cells),
                      **({"cells": _points(cells)} if cells[0] > cells[-1] else {}), **({"label": label} if label else {}),
                      **({"group": group} if len(group) > 1 else {}), "clue": clue, "solution": None})
    return {**{k: v for k, v in built.items() if k != "unnumberedRuns"}, "lightPaths": "line", "inserts": True, "looseClues": True,
            "preamble": preamble, "squareLabels": [[str(numbers.get((y, x), "")) for x in range(len(rows[0]))] for y in range(len(rows))],
            "printed": printed, **({"marked": marked} if marked else {}),
            "entries": entries(found[1], max(numbers.values())) + clued, "offGrid": lines,
            "unclued": [{"cells": _points(cells)} for _, cells in sorted(found[0].items())]}, None


def faults(puzzle, rows):
    """What is wrong with an `inserts` puzzle whose grid is `rows`: its lights, short words and lists are those the letters, marks,
    bars and preamble make, square for square."""
    if "inserts" not in puzzle:
        return []
    if puzzle["inserts"] is not True or puzzle.get("lightPaths") != "line" or puzzle.get("looseClues") is not True:
        return ["`inserts` is true, on a puzzle of `lightPaths` line and `looseClues`"]
    found, why = lights(rows, _squares(puzzle.get("printed"), "letter"), _squares(puzzle.get("marked"), "text"), puzzle.get("preamble"))
    if why or (why := list_fault(puzzle.get("offGrid") or [], found[1])):
        return [f"inserts: {why}"]
    keys = ("number", "position", "length", "cells")
    across = [e for e in puzzle["entries"] if e["direction"] == "across"]
    want = entries(found[1], min((e["number"] for e in across), default=1) - 1)
    out = [] if [[e.get(k) for k in keys] for e in across] == [[e.get(k) for k in keys] for e in want] and all(e.get("unnumbered") for e in across) \
        else ["inserts: the across entries are not the words between the printed letters, each read the way the page says"]
    held = [[{k: c[k] for k in ("x", "y")} for c in light["cells"]] for light in puzzle.get("unclued") or ()]
    return out if held == [_points(cells) for _, cells in sorted(found[0].items())] \
        else [*out, "inserts: the unclued lights are not the across lights round the letters A to Z, each read the way the preamble says"]
