"""The `tours` way of an `openGrid`: two knights each make a closed tour of the grid, and the answers of one list, one after another, are
the letters of one knight's tour (Listener 2407, a board of 12 by 12, and 2428, a cube opened out).

The page prints where each answer starts, for each knight by himself: his numbers are plain or underlined, or stand before or after a
dash. So a solved page is two rings of knight's moves through every square. Each has the numbers in their places, comes back to its start
by one more move, and lies on itself when the grid is turned half round, or, on a cube, when the cube is turned half round about the
middles of any two opposite sides, which is what gives each side its symmetry and two opposite sides one pattern.

Nothing is left to the solver but the way each knight went between his printed numbers. bits() counts those ways, and the price is an
upper bound: every walk of knight's moves that is at each number when its answer starts, also one that comes to a square twice. Half a tour
settles the other half, by the turn."""
import re
from itertools import product
from math import log2

import preamble_grants

WAY = "tours"
#: What the preamble has to say, each in its own words.
SAYS = {name: re.compile(said, re.I) for name, said in {
    "that two knights make closed tours": r"\btwo\s+knights\b.{0,60}?\bmake\s+independent\s+closed\s+tours\b",
    "that each visits every square once": r"\beach\s+knight\s+visiting\s+each\s+square\s+once\s+only\b",
    "that the moves of each have half-turn symmetry":
        r"\bmoves\s+of\s+each\s+(?:tour|knight)\s+give\s+180\s+degree\s+symmetry\s+to\s+the\s+halves\s+of\s+(?:the\s+grid|each\s+side\s+of\s+the\s+cube)\b",
    "that they spell the answers one after another": r"\bconsecutively\s+spell(?:ing|\s+out)\b",
    "that each ends one move from its start": r"\b(?:finishing|stopping)\s+one\s+move\s+from\s+the\s+start\b",
}.items()}
#: The page's diagram folds to a cube, and then the symmetry is this.
CUBE = re.compile(r"\bdiagram\s+represents\s+an\s+opened-out\s+cube\b", re.I)
CUBE_SAYS = re.compile(r"\bhalves\s+of\s+each\s+side\s+of\s+the\s+cube,?\s+and\s+an\s+identical\s+pattern\s+to\s+each\s+pair\s+of\s+opposite\s+sides\b", re.I)
#: No knight comes to the squares that print a date: "conveniently missing the date".
DATE = re.compile(r"\bmissing\s+the\s+date\b", re.I)
LEAPS = tuple((x * a, y * b) for x, y in ((1, 2), (2, 1)) for a in (1, -1) for b in (1, -1))


def names(text, dashed):
    """The answers that start where `text` is printed: (the knight, 0 or 1, the number) each. "1 1̲" and, on a `dashed` page, "1-1" are both
    knights' first; "3-" is the first knight's and "-3" the other's. None where it names no answer, as a year does on a dashed page."""
    text = re.sub("[\u2013\u2212]", "-", text or "").strip()
    if dashed:
        found = re.fullmatch(r"(\d*)-(\d*)", text)
        return [(k, int(n)) for k, n in enumerate(found.groups()) if n] or None if found else None
    out = []
    for name in text.split():
        if not re.fullmatch(r"\d+|(?:\d\u0332?)*\d\u0332", name):
            return None
        out.append((int("\u0332" in name), int(name.replace("\u0332", ""))))
    return out or None


def page(puzzle):
    """(the name (knight, number) of each clue line, {name: its square}, the squares that print a date) of the page; a line whose label is
    no one name has None."""
    labels = [item.get("label") for item in puzzle.get("offGrid") or []]
    dashed = any(re.search("[-\u2013\u2212]", label or "") for label in labels)
    called = [found[0] if (found := names(label, dashed)) and len(found) == 1 else None for label in labels]
    at, dates = {}, set()
    for mark in puzzle.get("marked") or ():
        square, found = (mark["x"], mark["y"]), names(mark.get("text"), dashed)
        if found is None:
            dates.add(square)
        for name in found or ():
            at.setdefault(name, []).append(square)
    return called, at, dates


def board(squares, size, laid):
    """(each square's knight's moves, the half-turns, each {square: square}) of the grid, or of the cube that its net folds to, `laid`
    (open_grid.cube_laid). A move on the cube goes two squares on and one aside, or one and then two, as if the next side lay flat."""
    if not laid:
        return ({sq: {to for dx, dy in LEAPS if (to := (sq[0] + dx, sq[1] + dy)) in squares} for sq in squares},
                [{(x, y): (size[0] - 1 - x, size[1] - 1 - y) for x, y in squares}])
    side = size[0] // (max(x for x, _ in laid) + 1)
    # a square is the way its side points out and its middle, in halves of a square from the middle of the cube
    on = {(fx * side + i, fy * side + j): (out, tuple((2 * i + 1 - side) * r + (2 * j + 1 - side) * d + side * o for r, d, o in zip(right, down, out)))
          for (fx, fy), (right, down, out) in laid.items() for i, j in product(range(side), repeat=2)}
    at = {place: sq for sq, place in on.items()}

    def go(out, mid, by):
        """One square on by `by`, over the edge if need be: the same three of where that is."""
        mid = tuple(a + 2 * b for a, b in zip(mid, by))
        if max(abs(a) for a, o in zip(mid, out) if not o) < side:
            return out, mid, by
        return by, tuple(side * b + (side - 1) * o if b or o else a for a, b, o in zip(mid, by, out)), tuple(-o for o in out)

    def aside(out, by):
        k = next(k for k in range(3) if not out[k] and not by[k])
        return [tuple(sign * (i == k) for i in range(3)) for sign in (1, -1)]

    moves = {}
    for sq, (out, mid) in on.items():
        to = set()
        for k, sign in product((k for k in range(3) if not out[k]), (1, -1)):
            one = go(out, mid, tuple(sign * (i == k) for i in range(3)))
            two = go(*one)
            to |= {at[go(two[0], two[1], by)[:2]] for by in aside(two[0], two[2])}
            to |= {at[go(*go(one[0], one[1], by))[:2]] for by in aside(one[0], one[2])}
        moves[sq] = {one for one in to if one in squares and one != sq}
    turns = [{sq: at[tuple(tuple(s * v for s, v in zip(signs, part)) for part in on[sq])] for sq in squares}
             for signs in ((1, -1, -1), (-1, 1, -1), (-1, -1, 1))]
    return {sq: to for sq, to in moves.items() if sq in squares}, turns


def net(puzzle, cube_laid):
    """(the squares a knight visits, the sides of the cube as `cube_laid` lays them, or None on a flat grid, a fault or None)."""
    squares = {(e["position"]["x"] + k, e["position"]["y"]) for e in puzzle["entries"] for k in range(e["length"])}
    size, dates = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), page(puzzle)[2]
    said = preamble_grants.stated(puzzle)
    if dates and not (DATE.search(said) and dates <= squares):
        return None, None, f"no clue has the number printed at {' '.join(f'{x},{y}' for x, y in sorted(dates)[:5])}"
    laid = None
    if CUBE.search(said):
        side = next((n for n in range(size[0], 0, -1) if 6 * n * n == len(squares)), None)
        laid = side and cube_laid({(x // side, y // side) for x, y in squares})
        if not laid:
            return None, None, "its squares are no net of six sides that folds to a cube"
    elif len(squares) != size[0] * size[1]:
        return None, None, "its grid is no full rectangle, and its preamble says nothing of a cube"
    squares -= dates
    if any(set(turn.values()) != squares for turn in board(squares, size, laid)[1]):
        return None, None, "the squares that print a date do not turn into each other"
    return squares, laid, None


def page_faults(puzzle, cube_laid):
    """What is wrong with a `tours` page, solved or not."""
    said = preamble_grants.stated(puzzle)
    if missing := [name for name, words in SAYS.items() if not words.search(said)]:
        return [f"openGrid {WAY}: the preamble does not say {missing[0]}"]
    if CUBE.search(said) and not CUBE_SAYS.search(said):
        return [f"openGrid {WAY}: the preamble does not say that opposite sides of the cube have one pattern"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way"}):
        return [f"openGrid {WAY}: takes no `{odd[0]}`"]
    if any(map(any, puzzle["squareLabels"])):
        return [f"openGrid {WAY}: its numbers are `marked`, not the names of its squares"]
    called, at, _ = page(puzzle)
    each = [sum(name is not None and name[0] == k for name in called) for k in (0, 1)]
    if called != [(k, n) for k in (0, 1) for n in range(1, each[k] + 1)] or not all(each):
        return [f"openGrid {WAY}: its clues are not the one knight's answers and then the other's, each numbered from 1"]
    if odd := [name for name in {*called, *at} if len(at.get(name, ())) != 1 or name not in called]:
        return [f"openGrid {WAY}: a number that is not one clue's and `marked` in one square: {min(odd)[1]} of knight {min(odd)[0] + 1}"]
    squares, _, why = net(puzzle, cube_laid)
    if why:
        return [f"openGrid {WAY}: {why}"]
    if off := [f"{x},{y}" for name in called for x, y in at[name] if (x, y) not in squares]:
        return [f"openGrid {WAY}: numbers outside the squares a knight visits: {off[:5]}"]
    return []


def walks(moves, pins):
    """How many walks of knight's moves are at each square of `pins` in its turn: a square or None for each step, the first and last squares."""
    here = {pins[0]: 1}
    for pin in pins[1:]:
        on = {}
        for sq, many in here.items():
            for to in moves[sq]:
                if pin in (None, to):
                    on[to] = on.get(to, 0) + many
        here = on
    return sum(here.values())


def bits(moves, turns, starts):
    """The choice, in bits, of a tour with its numbers in their places: `starts` is the square, or None, of each of its steps. By the turn that
    takes each step of the tour to the one half a tour on, the second half is the first again, with its numbers too."""
    half, ways = len(starts) // 2, 0
    for turn in turns:    # a half-turn undoes itself
        pins = [(one, turn.get(two)) for one, two in zip(starts, starts[half:])]
        if all(None in pin or pin[0] == pin[1] for pin in pins):
            ways += walks(moves, [one or two for one, two in pins] + [turn[starts[0]]])
    return log2(ways) if ways else None


def drawn_moves(puzzle):
    """The knight's moves that the page draws, each the two squares whose middles it joins: a line through three is two moves."""
    for line in puzzle.get("drawn") or ():
        for (x, y), (u, v) in zip(line["points"], line["points"][1:]):
            a, b = (int(x), int(y)), (int(u), int(v))
            by = b[0] - a[0], b[1] - a[1]
            if by in LEAPS:
                yield a, b
            elif (by[0] / 2, by[1] / 2) in LEAPS:
                mid = a[0] + by[0] // 2, a[1] + by[1] // 2
                yield a, mid
                yield mid, b


def laid(puzzle, letters, cube_laid):
    """(faults, the name of each line, its squares, its bits of choice, those of both tours) of a solved page whose grid holds `letters`,
    {square: letter}."""
    squares, sides, _ = net(puzzle, cube_laid)
    moves, turns = board(squares, (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), sides)
    called, at, dates = page(puzzle)
    out, title, runs, own, tours, starts = [], [], [], [], ([], []), ([], [])
    for k, (name, item) in enumerate(zip(called, puzzle["offGrid"]), 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid {WAY}: line {k}: {word or 'no answer'} does not read along its `path`")
            continue
        if [run[0]] != at[name]:
            out.append(f"openGrid {WAY}: line {k}: {word} does not start at its number")
        title.append(f"line {k} {word}")
        runs.append(run)
        tours[name[0]].extend(run)
        starts[name[0]].extend([run[0], *[None] * (len(run) - 1)])
    if filled := [f"{x},{y}" for x, y in sorted(dates) if letters.get((x, y))]:
        out.append(f"openGrid {WAY}: a letter in a square that prints a date: {' '.join(filled)}")
    if out:
        return out, title, runs, own, 0
    total, made = 0, set()
    for k, (tour, pins) in enumerate(zip(tours, starts), 1):
        steps = list(zip(tour, tour[1:] + tour[:1]))
        edges = {frozenset(step) for step in steps}
        if off := [step for step in steps if step[1] not in moves.get(step[0], ())]:
            out.append("openGrid {}: knight {}: no knight's move, {},{} to {},{}".format(WAY, k, *off[0][0], *off[0][1]))
        elif len(tour) != len(squares) or set(tour) != squares:
            out.append(f"openGrid {WAY}: knight {k} does not visit each square once: {len(tour)} steps, {len(set(tour))} of {len(squares)} squares")
        elif any({frozenset(turn[sq] for sq in edge) for edge in edges} != edges for turn in turns):
            out.append(f"openGrid {WAY}: the moves of knight {k} do not have the half-turn symmetry the preamble says")
        elif (price := bits(moves, turns, pins)) is None:
            out.append(f"openGrid {WAY}: no half-turn takes the tour of knight {k} to itself half a tour on")
        else:
            total += price
        made |= edges
    if not out and (off := [move for move in drawn_moves(puzzle) if frozenset(move) not in made]):
        out.append("openGrid {}: neither knight makes the move the page draws, {},{} to {},{}".format(WAY, *off[0][0], *off[0][1]))
    for k, run in enumerate([] if out else runs):
        first = called[k][0]
        after = k + 1 if k + 1 < len(runs) and called[k + 1][0] == first else called.index((first, 1))
        own.append(log2(walks(moves, [run[0], *[None] * (len(run) - 1), runs[after][0]])))
    return out, title, runs, own, total
