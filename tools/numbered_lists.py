"""The pages that number each list of their clues from 1 (`numberedLists`; Listeners 3140 and 3216, two Test matches): a barred
grid whose edges name a list for the lights of some rows or columns, so that one number stands in it several times and a square may
print two.

A list is {"name", "way", "lines": [first, last]}: `way` is how its lights run ("across", "back" for right to left, "down", "up"),
and `lines` are its rows or columns, counted from 1 at the top or left, in the order its numbers go. Where a line is in a list each
way, it holds two lights, and each list has the one at the end it reads from. That gives every light its list and number, and so
every square what it prints, which `faults` holds the page to, square for square. A list whose numbers do not go by its lines has
them as `numbers`, one for each light in that order (book-9037, where a down light is numbered for the across clue it goes with).
A list whose numbers go on from the one before says the first of them, `from` (Listener 3248: across 1 to 16 and down 17 to 30); then
no number is two lights', and `label` is the number alone.

An entry keeps the number light_cells gives it, and `label` is what the page calls it, "3 England 1st innings".

What a reader types for tools/file_typed_pages.py, beside a `.grid` as any:
    <id>.lists    "England 1st innings | back | 12-1", a line for each list, in the page's order; "| from 17" at its end says `from`
    <id>.numbers  "3 9 11", a line for each number printed, so two for a square that prints two
    <id>.txt      "A 20 [3 England 1st innings] the clue (9)", under "# " the heading printed over the list; "A 20" is the light by
                  light_cells' numbers"""
import re
from collections import Counter, defaultdict
from pathlib import Path

import groups
from grid_lights import light_cells, read_grid

LINE = re.compile(r"([^|\d][^|]*?)\s*\|\s*(across|back|down|up)\s*\|\s*(\d{1,2})-(\d{1,2})(?:\s*\|\s*from (\d{1,2}))?")
#: The whole clue of a light whose answer goes on from another's, by the number the page gives that one.
POINTER = re.compile(r"See (\d{1,2})\.?")
#: Each way, by the direction of an entry that runs so, and whether it is read from the far end.
WAYS = {"across": ("across", False), "back": ("across", True), "down": ("down", False), "up": ("down", True)}


def read_lists(text):
    """The lists a reader's <id>.lists says, or None where a line is no such."""
    found = [LINE.fullmatch(line.strip()) for line in text.splitlines() if line.strip()]
    return [{"name": m[1], "way": m[2], "lines": [int(m[3]), int(m[4])], **({"from": int(m[5])} if m[5] else {})} for m in found] if found and all(found) else None


def typed(folder, stem):
    """Whether a reader types the page `stem` in lists."""
    return (Path(folder) / f"{stem}.lists").exists()


def layout(stems):
    """((the lists, the grid's rows, {square: its numbers, low first}), None) as every reader has them, two or more; (None, why)
    where they differ. `stems`: each reader's files' path, less the ending."""
    said = []
    for stem in stems:
        lists, numbers = Path(f"{stem}.lists"), Path(f"{stem}.numbers")
        lists = read_lists(lists.read_text(encoding="utf-8")) if lists.exists() else None
        rows, held = read_grid(Path(f"{stem}.grid")), defaultdict(list)
        lines = [line.split() for line in numbers.read_text(encoding="utf-8").splitlines() if line.strip()] if numbers.exists() else []
        if not lists or not rows or not lines or any(len(line) != 3 or not all(w.isdigit() for w in line) for line in lines):
            return None, "held: lists numbered apart want the .lists, .grid and .numbers of every reader, whole"
        for number, y, x in (map(int, line) for line in lines):
            held[y, x].append(number)
        said.append((lists, rows, {at: sorted(found) for at, found in held.items()}))
    if len(said) < 2 or any(s != said[0] for s in said):
        return None, "held: lists numbered apart want two readers who type the .lists, the .grid and the .numbers alike"
    return said[0], None


def lights(lists, rows):
    """([(the list's name, number, the entry's (number, direction), its squares in the order read)], None) of every light of the
    grid `rows`, list by list; or (None, why) where the lists do not take each light once."""
    by_line = defaultdict(list)
    for (number, way), cells in light_cells(rows).items():
        by_line[way, cells[0][0 if way == "across" else 1] + 1].append(((number, way), cells))
    if len({part["name"] for part in lists}) != len(lists):
        return None, "two lists of one name"
    if any("from" in part for part in lists) and any("numbers" in part for part in lists):
        return None, "a list with `from` beside one with `numbers`"
    both = Counter((WAYS[part["way"]][0], n) for part in lists for n in _lines(part))
    out, runs_on = [], any("from" in part for part in lists)
    for part in lists:
        way, far = WAYS[part["way"]]
        mine = []
        for n in _lines(part):
            held = sorted(by_line.get((way, n), ()), key=lambda light: light[1])
            if both[way, n] > 1:
                if len(held) != 2 or both[way, n] != 2:
                    return None, f"{'row' if way == 'across' else 'column'} {n} is in {both[way, n]} lists and holds {len(held)} lights"
                held = held[1:] if far else held[:1]
            for key, cells in held[::-1] if far else held:
                mine.append((key, cells[::-1] if far else cells))
        if runs_on and part.get("from", 1) != len(out) + 1:
            return None, f"{part['name']} does not go on from {len(out)}, the number before it"
        first = part.get("from", 1)
        numbers = part.get("numbers") or [*range(first, first + len(mine))]
        if "numbers" in part and sorted(numbers) != [*range(1, len(mine) + 1)]:
            return None, f"the numbers of {part['name']} are not 1 to {len(mine)}, one for each light"
        out += [(part["name"], number, *light) for number, light in sorted(zip(numbers, mine))]
    taken = Counter(key for _, _, key, _ in out)
    if odd := sorted(key for cells in by_line.values() for key, _ in cells if taken[key] != 1):
        return None, f"{odd[0][0]}-{odd[0][1]} is in {taken[odd[0]]} lists"
    return out, None


def named(lists, name, number):
    """What the page calls the light `number` of the list `name`: the number alone where the lists run on (`from`)."""
    return f"{number}" if any("from" in part for part in lists) else f"{number} {name}"


def _lines(part):
    first, last = part["lines"]
    return range(first, last + 1) if first <= last else range(first, last - 1, -1)


def printed(found, numbers):
    """{(y, x): its `squareLabels` text} of the squares where the lights `found` (lights()) start, an across light's number before a
    down one's; or the first square whose `numbers` ({(y, x): [number]}, as printed) are not those. A page may print once a number
    that is both lights'."""
    at = defaultdict(list)
    for _, number, (_, way), cells in sorted(found, key=lambda light: light[2][1]):
        at[cells[0]].append(number)
    for square in sorted({*at, *numbers}):
        said, made = sorted(numbers.get(square, ())), at.get(square, [])
        if said != sorted(made):
            if said != sorted(set(made)):
                return square
            at[square] = said
    return {square: " ".join(map(str, held)) for square, held in at.items()}


def link(clues, called):
    """Give each clue of `clues` ({light id: clue}) that another's "See 9" points to its `group`: 9 is what the page calls the
    head (`called`, {light id: name}), which names one light only where the lists run on."""
    at = {name: lid for lid, name in called.items()}
    for lid, clue in list(clues.items()):
        if (m := POINTER.fullmatch(clue.get("text") or "")) and (head := at.get(m[1])) in clues and head != lid:
            clues[head]["group"] = [*clues[head].get("group", [head]), lid]


def puzzle_of(fgl, laid, told, called):
    """(the unsolved puzzle, None) of a page in lists, or (None, why). `laid`: the reading, its "clues" by our numbers; `told`:
    layout()'s; `called`: the names typed of the lights (typed_forms.names_typed)."""
    lists, rows, numbers = told
    found, why = lights(lists, rows)
    if why:
        return None, why
    labels = printed(found, numbers)
    if isinstance(labels, tuple):
        return None, f"the square {labels} prints {numbers.get(labels, [])}, which the lists do not make"
    names = {f"{n}-{way}": named(lists, name, number) for name, number, (n, way), _ in found}
    if odd := sorted(lid for lid in {*names, *called, *laid["clues"]} if names.get(lid) != called.get(lid) or lid not in laid["clues"]):
        return None, f"the clue at {odd[0]} is typed as {called.get(odd[0])!r}, where the lists make it {names.get(odd[0])!r}"
    puzzle = fgl.build(laid, rows)
    cells_of = {key: cells for _, _, key, cells in found}
    for entry in puzzle["entries"]:
        cells = [{"x": x, "y": y} for y, x in cells_of[entry["number"], entry["direction"]]]
        entry["label"] = names[f"{entry['number']}-{entry['direction']}"]
        if cells[0] != entry["position"]:
            entry |= {"position": cells[0], "cells": cells}
    return {**puzzle, "lightPaths": "line", "squareLabels": [[labels.get((y, x), "") for x in range(len(rows[0]))] for y in range(len(rows))],
            "numberedLists": lists}, None


def fitted(across, down, cols, most=100_000):
    """(the grid's rows, the number of each down light in the order `lights` takes them) of a page with no black square whose
    `across` words fill its rows in turn and whose `down` words, in any order, fill its columns; or (None, why) where that is
    not one grid. The words are as entered, and `most` bounds the places tried."""
    letters, cuts = "", set()
    for word in across:
        letters += word
        cuts.add(len(letters))
    height = len(letters) // cols
    if len(letters) != cols * height or not all(cols * y in cuts for y in range(1, height + 1)):
        return None, f"the across answers do not fill rows of {cols}"
    if sum(map(len, down)) != len(letters):
        return None, "the down answers do not fill the columns"
    columns = [letters[x::cols] for x in range(cols)]
    places = [[(x, y) for x, column in enumerate(columns) for y in range(height) if column.startswith(word, y)] for word in down]
    order, found, tried = sorted(range(len(down)), key=lambda n: len(places[n])), [], 0

    def place(k, taken, at):
        nonlocal tried
        if k == len(order):
            found.append(at)
            return
        n = order[k]
        for x, y in places[n]:
            tried += 1
            if len(found) > 1 or tried > most:
                return
            squares = {(x, y + i) for i in range(len(down[n]))}
            if not squares & taken:
                place(k + 1, taken | squares, {**at, (x, y): n})
    place(0, set(), {})
    if len(found) != 1 or tried > most:
        return None, "the down answers go in the columns " + ("no way" if not found else "more than one way")
    right = {divmod(cut - 1, cols) for cut in cuts if cut % cols}
    below = {(y - 1, x) for x, y in found[0] if y}
    rows = ["".join(".rb+"[((y, x) in right) + 2 * ((y, x) in below)] for x in range(cols)) for y in range(height)]
    return (rows, [found[0][at] + 1 for at in sorted(found[0])]), None


def faults(puzzle, rows):
    """What is wrong with the `numberedLists` of a puzzle whose grid is `rows`: its lists take each light once, and make the
    number in every square, each entry's `label` and the way it is read; and each group of clues is one list in its own order."""
    if "numberedLists" not in puzzle:
        return []
    if puzzle.get("lightPaths") != "line":
        return ["numberedLists goes with lightPaths line"]
    found, why = lights(puzzle["numberedLists"], rows)
    if why:
        return [f"numberedLists: {why}"]
    out = []
    said = {(y, x): text for y, row in enumerate(puzzle.get("squareLabels") or ()) for x, text in enumerate(row) if text}
    if not all(re.fullmatch(r"\d+( \d+)*", text) for text in said.values()) \
            or printed(found, {at: [*map(int, text.split())] for at, text in said.items()}) != said:
        out.append("numberedLists: squareLabels is not the numbers the lists give the squares")
    want = {key: (named(puzzle["numberedLists"], name, number), cells) for name, number, key, cells in found}
    held = {(e["number"], e["direction"]): (e.get("label"), [(y, x) for x, y in groups.cells(e)]) for e in puzzle["entries"]}
    if odd := sorted(key for key in {*want, *held} if want.get(key) != held.get(key)):
        out.append(f"numberedLists: {odd[0][0]}-{odd[0][1]} is not the light, label and way its list gives it")
    lists = defaultdict(list)
    for name, _, (n, way), _ in found:
        lists[name].append(f"{n}-{way}")
    if [g.get("lights") for g in puzzle.get("clueGroups") or ()] != [lists[part["name"]] for part in puzzle["numberedLists"]]:
        out.append("numberedLists: clueGroups is not each list's clues in the order of its numbers")
    return out
