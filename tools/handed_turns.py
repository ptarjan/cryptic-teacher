"""An open grid whose answers turn left at each L and right at each R (`openGrid.handed`, Listener 3633).

The page says only that the solver must find the rule by which answers go in, so the key is written with the printed solution,
never before it. An answer sets off across or down and turns on its own letters, so its first square and its first way fix its
whole `path`. The clues are in the usual order: those that set off across along the rows, and then those that set off down.
The bars the solver adds are the sides that no answer crosses. They are the same turned half round where the preamble says so."""
import re
from collections import Counter
from math import comb, log2

import preamble_grants

KEY = "handed"
#: The words of a page whose way of entry the solver has to find.
RULE = re.compile(r"\bdeduce\s+the\s+rule\s+dictating\s+how\s+the\s+answers\s+are\s+to\s+be\s+entered\b", re.I)
HALF_TURN = re.compile(r"\bbars\s+should\s+be\s+added\s+\(the\s+finished\s+grid\s+is\s+180\s+degrees\s+symmetrical\)", re.I)
ACROSS, DOWN = (1, 0), (0, 1)


def stated(puzzle):
    """Whether the preamble of an open grid that prints no name leaves the rule of entry to the solver."""
    return "openGrid" in puzzle and not any(map(any, puzzle.get("squareLabels") or [])) and bool(RULE.search(preamble_grants.stated(puzzle)))


def filed(puzzle):
    return isinstance(puzzle.get("openGrid"), dict) and KEY in puzzle["openGrid"]


def path(word, at, by):
    """The squares of `word` from the square `at`, set off `by` a step: left turns follow an L and right turns an R."""
    out = []
    for ch in word:
        out.append(at)
        x, y = by
        by = {"L": (y, -x), "R": (-y, x)}.get(ch, by)
        at = at[0] + by[0], at[1] + by[1]
    return out


def sides(size):
    """Every side between two squares of a grid of `size`, each as its two squares."""
    cols, rows = size
    return {((x, y), (x + dx, y + dy)) for x in range(cols) for y in range(rows) for dx, dy in (ACROSS, DOWN) if x + dx < cols and y + dy < rows}


def crossed(runs):
    """The sides that the lines `runs` pass."""
    return {tuple(sorted(pair)) for run in runs for pair in zip(run, run[1:])}


def barred(thick):
    """The sides with a bar in `thick`, rows as a puzzle's `bars`."""
    return {((x, y), to) for y, row in enumerate(thick) for x, ch in enumerate(row)
            for to, marks in (((x + 1, y), "r+"), ((x, y + 1), "b+")) if ch in marks}


def order_fault(called, runs, ways):
    """Why the lines are not those across along the rows and then those down, or None. `called` names them."""
    key = [(way == DOWN, run[0][1], run[0][0]) for run, way in zip(runs, ways)]
    return next((f"{b} is not after {a} in the usual order of lights" for a, b, k, m in zip(called, called[1:], key, key[1:]) if m <= k), None)


def start_bits(puzzle, lines):
    """(the bits of choice of where all the `lines` start, [those of each line alone]). A start is a square and a way, across or
    down, and the clues are in the order of their starts: all across along the rows, and then all down. So the lines choose a set
    of starts. Each alone has those between the line before it and the line after that keep it in the grid and cover the squares
    that no other line does, for faults() lets no square go without a line."""
    cols, rows = size_of(puzzle)
    starts = [((x, y), by) for by in (ACROSS, DOWN) for y in range(rows) for x in range(cols)]
    runs = [[tuple(map(int, sq.split(","))) for sq in item["path"].split()] for item in lines]
    at = [-1, *(next(k for k, start in enumerate(starts) if path(item["solution"], *start) == run) for item, run in zip(lines, runs)), len(starts)]
    uses, own = Counter(sq for run in runs for sq in set(run)), []
    for item, run, before, after in zip(lines, runs, at, at[2:]):
        alone = {sq for sq in run if uses[sq] == 1}
        others = (path(item["solution"], *start) for start in starts[before + 1:after])
        own.append(log2(sum(alone <= set(one) and all(0 <= x < cols and 0 <= y < rows for x, y in one) for one in others)))
    return log2(comb(len(starts), len(lines))), own


def size_of(puzzle):
    return puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]


def lay(puzzle, letters, told, thick):
    """({line id: its `path`}, None) of the answers `told` in the printed `letters`, or (None, why). `thick` is the bars printed on
    the solution. Each answer has one place, from bar to bar, in the clues' order, and every side is either barred or crossed."""
    size, walls = size_of(puzzle), barred(thick)
    if len(thick) != size[1] or any(len(row) != size[0] for row in thick):
        return None, "the bars of --bars are not {} by {}".format(*size)
    open_sides, laid, ways = sides(size) - walls, {}, []
    for cid, word in told.items():
        places = []
        for at in sorted(letters, key=lambda at: at[::-1]):
            for by in (ACROSS, DOWN):
                run = path(word + "?", at, by)
                before = tuple(sorted(((at[0] - by[0], at[1] - by[1]), at)))
                if [letters.get(sq) for sq in run[:-1]] == list(word) and crossed([run[:-1]]) <= open_sides \
                        and tuple(sorted(run[-2:])) not in open_sides and before not in open_sides:
                    places.append((run[:-1], by))
        if len(places) != 1:
            return None, f"{cid}: {word} goes in at {len(places)} places of the printed solution, turned left at L and right at R from bar to bar"
        laid[cid], by = places[0]
        ways.append(by)
    if why := order_fault(list(told.values()), list(laid.values()), ways):
        return None, why
    if left := sorted(open_sides - crossed(laid.values())):
        return None, f"{len(left)} sides have no bar on the printed solution, and no answer crosses them: {left[:5]}"
    return {cid: " ".join(f"{x},{y}" for x, y in run) for cid, run in laid.items()}, None


def faults(puzzle, lines, letters):
    """What is wrong with the solved `lines` of a `handed` page over the grid's `letters`."""
    if not stated(puzzle) or puzzle["openGrid"] != {KEY: True}:
        return ["openGrid: `handed` is alone, and of a page whose preamble leaves the rule of entry to the solver"]
    if not letters or not all(item.get("solution") and item.get("path") for item in lines):
        return ["openGrid: `handed` is the rule the solution shows, so it is written with the answers and each line's `path`"]
    out, called, runs, ways = [], [], [], []
    for k, item in enumerate(lines, 1):
        run, word = [tuple(map(int, at.split(","))) for at in item["path"].split()], item["solution"]
        way = next((by for by in (ACROSS, DOWN) if path(word, run[0], by) == run), None)
        called.append(f"line {k} {word}")
        if not way:
            out.append(f"openGrid: {called[-1]}: its `path` does not turn left at each L and right at each R")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid: {called[-1]}: it does not read along its `path`")
        runs.append(run)
        ways.append(way)
    if out:
        return out
    if why := order_fault(called, runs, ways):
        return [f"openGrid: {why}"]
    if bare := sorted(set(letters) - {sq for run in runs for sq in run}):
        return [f"openGrid: no line runs through these squares: {bare[:5]}"]
    (cols, rows), over = size_of(puzzle), crossed(runs)
    # the side past an end is a bar: one that another line crosses would carry the answer on
    for name, item, run, way in zip(called, lines, runs, ways):
        if tuple(sorted(path(item["solution"] + "?", run[0], way)[-2:])) in over:
            out.append(f"openGrid: {name}: no bar ends it, for another line crosses the side it stops at")
    if not out and HALF_TURN.search(preamble_grants.stated(puzzle)):
        bars = sides((cols, rows)) - over
        turned = {tuple(sorted((cols - 1 - x, rows - 1 - y) for x, y in side)) for side in bars}
        if odd := sorted(bars - turned):
            out.append(f"openGrid: the bars round the lines are not the same turned half round: {odd[:5]}")
    return out
