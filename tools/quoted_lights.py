"""Quotations for clues (`quotedLights`, Listener 705, "Getting Poets Down"): the letters printed in the squares name the down lights, each a
poet or a piece of one, and the numbers the across lights, each a word left out of a quotation. The page's one list is the quotations,
each under the letters of its poet's lights ("F.-R.") and with the numbers of its missing words in its text ("Such 28s and objects").
So a quotation is a clue line with no one answer of its own (`noAnswer`), and each light's clue is the `lines` that name it."""
import re

KEY = "quotedLights"
#: The words of a preamble that give the page its form.
SAYS = re.compile(r"\bdown clues, indicated by letters of the alphabet, require as answer the name of the poet from whom the quotation is taken\s?;"
                  r" the numbered clues require the missing words\b")
#: The names a quotation stands under: one letter, or the letters of the lights that hold its poet's name in turn.
LABEL = re.compile(r"[A-Z](?:\.-[A-Z]\.)?")


def cited(line):
    """The names of the lights that a quotation is a clue of: its label's letters and the numbers in its text."""
    return {*re.findall(r"[A-Z]", line.get("label") or ""), *re.findall(r"(?<!\d)\d{1,2}(?!\d)", line["clue"]["text"])}


def name_of(entry):
    """What the page calls the light: its letter, or its number."""
    return entry.get("label") or str(entry["number"])


def lines_of(lines):
    """{a light's name: the clue lines that name it, counted from 1}."""
    out = {}
    for k, line in enumerate(lines, 1):
        for name in cited(line):
            out.setdefault(name, []).append(k)
    return out


def faults(puzzle):
    """What is wrong with a page of `quotedLights`: a preamble that does not say so, a line under no letters or with an answer of its own, a
    name no light has, or a light whose `lines` are not the quotations that name it."""
    if KEY not in puzzle:
        return []
    lines, named = puzzle.get("offGrid") or [], lines_of(puzzle.get("offGrid") or [])
    if puzzle[KEY] is not True or not SAYS.search(puzzle.get("preamble") or ""):
        return [f"{KEY}: the preamble does not say that the clues are quotations, for their poets and their missing words"]
    out = [f"{KEY}: clue line {k} stands under {line.get('label')!r}, which is not the letters of a poet's lights"
           for k, line in enumerate(lines, 1) if not LABEL.fullmatch(line.get("label") or "")]
    out += [f"{KEY}: clue line {k} has several answers, its poet and its words, and is not `noAnswer`" for k, line in enumerate(lines, 1) if line.get("noAnswer") is not True]
    lights = {name_of(e): e for e in puzzle["entries"]}
    if odd := sorted(set(named) - set(lights)):
        out.append(f"{KEY}: the quotations name {', '.join(odd)}, and no light has that name")
    return out + [f"{KEY}: {name} is named by the clue lines {named.get(name, [])}, and its clue is {e['clue'].get('lines')}"
                  for name, e in lights.items() if e["clue"].get("lines") != named.get(name) or e["direction"] != ("down" if name.isalpha() else "across")]


def puzzle_of(base, lights, labels, at, lines, preamble):
    """(the unsolved puzzle, None) of such a page, or (None, why): `base` the grid's own keys, `lights` {(number, way): cells} of it, `labels`
    its squareLabels ("A 1" where a square prints both), `at` {square: number} of them (lettered.numbers), `lines` the quotations."""
    lines = [{**line, "label": line["label"].upper() if len(line.get("label") or "") == 1 else line.get("label"), "noAnswer": True} for line in lines]
    named, entries, runs = lines_of(lines), [], []
    for (_, way), cells in lights.items():
        y, x = cells[0]
        name = next((part for part in labels[y][x].split() if part.isalpha() == (way == "down")), None)
        if name is None and len(cells) == 2:    # a run the page neither names nor clues
            runs.append({"x": x, "y": y, "direction": way})
            continue
        if name is None:
            return None, f"the {way} light at row {y + 1}, column {x + 1} prints no {'letter' if way == 'down' else 'number'}"
        if name not in named:
            return None, f"no quotation names the light {name}"
        entries.append({"number": at[y, x], "direction": way, "position": {"x": x, "y": y}, "length": len(cells),
                        **({"label": name} if way == "down" else {}), "clue": {"lines": named[name]}, "solution": None})
    puzzle = {**base, "squareLabels": labels, "looseClues": True, KEY: True, "offGrid": lines, "preamble": preamble, **({"unnumberedRuns": runs} if runs else {}),
              "entries": sorted(entries, key=lambda e: (e["direction"], e["number"]))}
    return (None, why) if (why := next(iter(faults(puzzle)), None)) else (puzzle, None)
