"""A cuboid drawn as its layers, each line of which goes straight through it from the number that names it (`openGrid` way
"cuboid", Listener 4176: "shown as four layers which solvers should imagine stacked in front of one another").

The page says how every line lies. A Width line runs along a row of its layer from its number to the opposite side. A line of the
other list names two numbers, and its clue ends with the lengths of its two parts, in that order: the part as long as a layer is
high runs up or down from its number to the opposite side, and the one as long as there are layers goes from the front layer to
the back, or from the back to the front, in the same place in each. So a number fixes its squares: nothing is left to choose, and
lines works all of them out. They are filed as each line's `cells`, which the site lights and types along, and faults holds the
file to them.

Squares that no line runs through hold their letters by the words round the edges alone, filed with a solve as the one
`uncluedPaths`."""
import re
from collections import Counter

import preamble_grants
from full_squares import _words, parts
from groups import cells, off_grid
from unclued_counts import number

WAY = "cuboid"
#: What the page has to say, each with the words that say it.
WORDS = {
    "the grid is a cuboid shown as layers": re.compile(r"\bcuboid, shown as (?P<many>\w+) layers\b[^.]*\bstacked in front of one another\b", re.I),
    "a letter is left out of each Width answer": re.compile(r"\bfrom each width answer a letter must be omitted wherever it occurs\b", re.I),
    "a Width line runs from its cell to the opposite side": re.compile(
        r"\brunning left or right from the indicated cell to the opposite side of its layer\b", re.I),
    "the other answers go in by two parts, in the order given": re.compile(r"\bentered in two parts\b[^.]*\bin the order given in brackets\b", re.I),
    "one part runs up or down from its cell to the opposite side": re.compile(
        r"\bvertical, running up or down from the indicated cell to the opposite side of its layer\b", re.I),
    "the other part runs through the layers": re.compile(
        r"\bstarts at the other indicated cell and runs through the grid from the front layer to the back or vice versa\b", re.I)}
#: The words the letters left out spell, and those of the path round the edges: how many of each.
LEFT_OUT = re.compile(r"\bletters omitted from width answers, in clue order, spell out (\w+) words?\b", re.I)
EDGES = re.compile(r"\((\w+) words in total\) are spelt out in a continuous path around the edges of the cuboid\b", re.I)
LAYER = re.compile(r"Layer (\d+)(?: \((front|back)\))?")
SPLIT = re.compile(r"\((\d)\+(\d)(?:, \w+ words)?\)$")


def filed(puzzle):
    return isinstance(puzzle.get("openGrid"), dict) and puzzle["openGrid"].get("way") == WAY


def layers(puzzle):
    """([the top left square (x, y) of each layer, front to back], (width, height)) by the words drawn over each, or (None, why)."""
    left, blocks = {at for e in puzzle["entries"] for at in cells(e)}, []
    while left:
        x, y = min(left, key=lambda at: (at[1], at[0]))
        wide = next(n for n in range(1, len(left) + 2) if (x + n, y) not in left)
        high = next(n for n in range(1, len(left) + 2) if (x, y + n) not in left)
        block = {(x + i, y + j) for i in range(wide) for j in range(high)}
        if not block <= left:
            return None, "its squares are not blocks, one for each layer"
        left -= block
        blocks.append(((x, y), (wide, high)))
    if len({size for _, size in blocks}) != 1:
        return None, "its layers are not all of one size"
    size, order = blocks[0][1], {}
    for words in puzzle.get("drawn") or ():
        if not (said := LAYER.fullmatch(words.get("words") or "")):
            continue
        x, y = words["at"]
        under = [at for at, _ in blocks if at[0] <= x < at[0] + size[0] and at[1] - 1 <= y < at[1]]
        if len(under) != 1 or int(said[1]) in order:
            return None, f"{words['words']} is not drawn over one layer of its own"
        order[int(said[1])] = (under[0], said[2])
    many = len(blocks)
    if sorted(order) != list(range(1, many + 1)) or {n: end for n, (_, end) in order.items() if end} != {1: "front", many: "back"} \
            or len({at for at, _ in order.values()}) != many:
        return None, "its layers are not numbered from the front to the back"
    if len({*size, many}) != 3:
        return None, "two of its sides are of one length, so a part's length does not say which way it runs"
    return ([order[n][0] for n in range(1, many + 1)], size), None


def lines(puzzle):
    """([the squares (x, y) of each line of the list, in the order its letters go in], None), or (None, why)."""
    box, why = layers(puzzle)
    if why:
        return None, why
    corners, (wide, high) = box
    at, marks = {}, Counter(m.get("text") for m in puzzle.get("marked") or ())
    for m in puzzle.get("marked") or ():
        for z, (left, top) in enumerate(corners):
            if left <= m["x"] < left + wide and top <= m["y"] < top + high:
                at[m.get("text")] = (m["x"] - left, m["y"] - top, z)
    sides = (wide, high, len(corners))

    def through(name, axis):
        """The squares from the number `name` to the opposite side along `axis`, or None where it is not at an end."""
        if marks[name] != 1 or name not in at or at[name][axis] not in (0, sides[axis] - 1):
            return None
        run = range(sides[axis]) if not at[name][axis] else range(sides[axis] - 1, -1, -1)
        stood = [(*at[name][:axis], n, *at[name][axis + 1:]) for n in run]
        return [(corners[z][0] + x, corners[z][1] + y) for x, y, z in stood]

    out, across = [], None
    for k, (_, item) in enumerate(off_grid(puzzle), 1):
        across = item["heading"] == "Width" if "heading" in item else across
        names, split = (item.get("label") or "").split(", "), SPLIT.search(item["clue"].get("text") or "")
        if across and len(names) == 1:
            runs = [through(names[0], 0)]
        elif across is False and len(names) == 2 and split and sorted(map(int, split.groups())) == sorted(sides[1:]):
            runs = [through(name, 1 if int(size) == high else 2) for name, size in zip(names, split.groups())]
        else:
            return None, f"line {k}, {item.get('label')}, is no Width line with one number, and no other with two and the lengths of its parts"
        if None in runs:
            return None, f"line {k}, {item['label']}: a number is not `marked` once, in a square at the side it runs from"
        out.append([sq for run in runs for sq in run])
    return out, None


def points(run):
    """The squares `run` as a line's `cells`."""
    return [{"x": x, "y": y} for x, y in run]


def lay(puzzle):
    """Gives each line of a cuboid's page the `cells` its numbers fix; why it cannot, or None. Any other page is left as it is."""
    if not filed(puzzle):
        return None
    runs, why = lines(puzzle)
    for (_, item), run in zip(off_grid(puzzle), runs or ()):
        item["cells"] = points(run)
    return why and f"held: {why}"


def cut(letters, many, spare=0):
    """Whether `letters` are `many` listed words end to end, the last `spare` of which need not be listed."""
    if not many:
        return not letters
    listed = _words()
    return any((letters[:n] in listed or many <= spare) and cut(letters[n:], many - 1, spare) for n in range(1, len(letters) + 1))


def edge_path_faults(puzzle, held, bare):
    """What is wrong with the one path round the edges: a letter to a square, from square to touching square of the cuboid, along its
    edges alone, none twice, as many words as the preamble says (the last, a title, need not be listed), and through every square of
    `bare`, those in no line, whose letters nothing else shows. No other path round the edges may read the same."""
    (corners, (wide, high)), _ = layers(puzzle)
    square = {(x, y, z): (left + x, top + y) for z, (left, top) in enumerate(corners) for x in range(wide) for y in range(high)}
    edge = {at: sq for at, sq in square.items() if sum(c in (0, end - 1) for c, end in zip(at, (wide, high, len(corners)))) > 1}
    given = puzzle.get("uncluedPaths") or []
    if len(given) != 1:
        return ["openGrid cuboid: a solve has one `uncluedPaths`, the words round the edges"]
    word, run = given[0]["solution"], [tuple(map(int, sq.split(","))) for sq in given[0]["path"].split()]
    if [held.get(sq) for sq in run] != list(word) or len(set(run)) != len(run):
        return [f"openGrid cuboid: {word} does not read along its path, a letter to a square"]
    step = {at: [to for axis in range(3) for by in (1, -1) if (to := (*at[:axis], at[axis] + by, *at[axis + 1:])) in edge] for at in edge}
    found, todo = [], [[at] for at in edge if held.get(edge[at]) == word[0]]
    while todo:
        path = todo.pop()
        if len(path) == len(word):
            found.append([edge[at] for at in path])
        else:
            todo += [[*path, to] for to in step[path[-1]] if to not in path and held.get(edge[to]) == word[len(path)]]
    if run not in found:
        return [f"openGrid cuboid: {word} does not run from square to touching square round the edges of the cuboid"]
    if len(found) > 1:
        return [f"openGrid cuboid: {word} reads {len(found)} ways round the edges"]
    many = number(EDGES.search(preamble_grants.stated(puzzle))[1])
    if not cut(word, many, 1):
        return [f"openGrid cuboid: {word} is not {many} words"]
    return [f"openGrid cuboid: squares in no line and not on the path, so nothing shows their letters: {lost}"] if (lost := sorted(bare - set(run))) else []


def faults(puzzle):
    """What is wrong with a cuboid's page, and with its solve: every line's `cells` are those its numbers fix (lines), a solved line reads
    along them, a Width answer is the word its clue counts (`alteration.from`) without one letter, wherever that is, and the
    letters left out and the path round the edges are words, as many as the preamble says."""
    preamble = preamble_grants.stated(puzzle)
    if lost := [said for said, words in {**WORDS, "the letters left out spell words": LEFT_OUT, "words run round the edges": EDGES}.items()
                if not words.search(preamble)]:
        return [f"openGrid cuboid: the preamble does not say that {lost[0]}"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way"}):
        return [f"openGrid cuboid: takes no `{odd[0]}`"]
    if any(map(any, puzzle["squareLabels"])):
        return ["openGrid cuboid: its numbers are `marked`, not the names of its squares"]
    runs, why = lines(puzzle)
    if why:
        return [f"openGrid cuboid: {why}"]
    if len(layers(puzzle)[0][0]) != number(WORDS["the grid is a cuboid shown as layers"].search(preamble)["many"]):
        return ["openGrid cuboid: the preamble counts other layers than are drawn"]
    items = [item for _, item in off_grid(puzzle)]
    if off := [item["label"] for item, run in zip(items, runs) if item.get("cells") != points(run) or "path" in item]:
        return [f"openGrid cuboid: lines whose `cells` are not the squares their numbers fix: {off[:5]}"]
    if not all(e.get("solution") for e in puzzle["entries"]):
        return []
    held, out, dropped = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}, [], ""
    for k, (item, run) in enumerate(zip(items, runs), 1):
        word, whole = item.get("solution") or "", (item.get("alteration") or {}).get("from") or ""
        if [held.get(sq) for sq in run] != list(word):
            out.append(f"openGrid cuboid: line {k}: {word or 'no answer'} does not read along its squares")
        elif len(item["label"].split(", ")) > 1:
            out += [f"openGrid cuboid: line {k}: {word} goes in whole, and is altered from {whole}"] if whole else []
        elif len(gone := [ch for ch in sorted(set(whole)) if whole.replace(ch, "") == word]) != 1:
            out.append(f"openGrid cuboid: line {k}: {word} is not {whole or 'a word'} without one letter wherever it occurs")
        elif str(len(whole)) != item["clue"].get("enumeration"):
            out.append(f"openGrid cuboid: line {k}: {whole} is not as long as its clue counts, {item['clue'].get('enumeration')}")
        else:
            dropped += gone[0]
    if out:
        return out
    if not cut(dropped, many := number(LEFT_OUT.search(preamble)[1])):
        out.append(f"openGrid cuboid: the letters left out, {dropped}, are not {many} words")
    return out + edge_path_faults(puzzle, held, set(held) - {sq for run in runs for sq in run})
