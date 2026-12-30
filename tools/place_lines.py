#!/usr/bin/env python3
"""Where the lines of an `openGrid` puzzle can lie, given the answers known so far.

    python3 tools/place_lines.py listener-2286 --fill <your fill>    # the answers known, any number of them missing
    python3 tools/place_lines.py listener-2286                       # what the numbers and the counts settle alone

A page of these prints only the square an answer starts in. The tool lays every line in each way the page's rule allows
(tools/open_grid.py, which also judges the finished fill) and takes away the layings that no grid can hold. It prints the
answers that contradict the rest, the lines whose way is settled, the letters they fix, and for each line not solved yet
the pattern its crossings leave in each direction. It reads no clue and guesses no answer.

THE COVER. Where the page's lines run across and down only (`cardinal`) and their counts add up to twice the squares, every
square is in one across line and one down line (solved Listener 2342 is so throughout), and each row and column is
tiled by the lines that start in it. That settles many directions before any clue is solved. The output says when it was used.

THE BENDS. A line of a maze (`touching`, Listener 2448) or of snakes and ladders (`own`, 1205) bends from square to square, so
its paths are listed only as far as open_grid.BENT_MOST: a long one waits until the first letters of the answers at the numbers
it could pass, and the letters other lines fix, leave fewer. Once every line is solved, the tool looks for the grids that hold
them all and fill every square, prints one and says whether there is another.

A line with a known answer is laid by its letters. When the answers cannot all stand, the tool finds small sets of them that
clash with one another whatever the rest are, and sets the fewest it can aside to go on with the others: one of each
set is wrong, not always one set aside.
"""
import argparse
import json
import time
from pathlib import Path

import groups
import open_grid
from az_letters import letters as az
from fetch_puzzle import resolve_puzzle
from puzzle_io import read_puzzle_view

ANY = "?"
#: Seconds the search for further forced directions may take. What it has not reached by then is printed as open.
SECONDS = 20
#: The same on a BENT page, where a trial of each path settles little that the answers do not.
BENT_SECONDS = 6
#: How many paths, or patterns, of one line of a BENT page are printed in full.
SHOWN = 6
ARROWS = {(1, 0): "right", (-1, 0): "left", (0, 1): "down", (0, -1): "up", (1, 1): "down-right", (-1, -1): "up-left",
          (1, -1): "up-right", (-1, 1): "down-left"}
#: Of these, the ones a line's first step names in full.
STRAIGHT = ("cardinal", "straight", "heading")


class Clash(Exception):
    """No grid holds what is left."""


class Page:
    """The lines of a puzzle: their names, starts and lengths, and whether its rows and columns are tiled by them."""

    def __init__(self, puzzle):
        self.puzzle, self.way = puzzle, open_grid.way_of(puzzle)
        self.size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
        self.squares = {sq for e in puzzle["entries"] for sq in groups.cells(e)}
        # the lines that read from a number, with the way their list says, if it does
        items, loose = puzzle.get("offGrid") or [], open_grid.free_lines(puzzle)
        self.lines = [(cid, item) for cid, item in groups.off_grid(puzzle) if not any(item is one for one in loose)]
        said = open_grid.headings(puzzle)
        self.to = {f"{k}-{groups.OFF_GRID}": said[k - 1][1] for k in range(1, len(items) + 1)}
        first = {cid: at for (cid, _), at in zip(groups.off_grid(puzzle), open_grid.begins(puzzle))}
        self.at = {cid: (first[cid] or [None])[0] for cid, _ in self.lines}
        self.count = {cid: groups.off_grid_count(puzzle, cid) for cid, _ in self.lines}
        self.holes, self.inferred = open_grid.pockets(puzzle), None
        self.bent = {}      # {(line, word, the letters held near its start): its paths}

    def tiled(self, known):
        """Whether each square is in one across and one down line, by the counts. One line with no count takes what is left."""
        if self.way != "cardinal":
            return False
        self.count.update({cid: len(word) for cid, word in known.items() if not self.count[cid]})
        left = 2 * len(self.squares) - sum(self.count.values())
        bare = [cid for cid, n in self.count.items() if not n]
        if len(bare) == 1 and 2 <= left <= max(self.size):
            self.inferred = bare[0]
            self.count[bare[0]], left = left, 0
        return not left and not any(n > max(self.size) for n in self.count.values())

    def layings(self, cid, item, word):
        """[({square: letter or ANY}, its direction, or the square it ends in)] of a line, `word` None where it is not solved."""
        n = self.count[cid]
        if not word and (not n or self.way == "split"):
            return None     # nothing says how far it goes
        # Unsolved, a line that fills its row lies there two ways, in the same squares: layings() would make them one.
        laid = [dict.fromkeys(run, ANY) for run in open_grid.runs(self.way, self.at[cid], n, self.size, open_grid.stops(self.puzzle),
                                                                  self.to[cid], self.puzzle.get("bars"))] \
            if not word and self.way in open_grid.RUNS else open_grid.layings(self.puzzle, {**item, "solution": word or ANY * n},
                                                                              self.at[cid], self.to[cid])
        out = []
        end = open_grid.square_of(item, "ends")
        for one in laid:
            if set(one) <= self.squares and end in (None, list(one)[-1]):
                run = list(one)
                by = ARROWS[open_grid.step(run[0], run[1], self.size)] if self.way in STRAIGHT and len(run) > 1 else ""
                # Two layings may start out alike and part at an edge, or, for `split`, cross at one square.
                ends = " ".join(f"{x},{y}" for x, y in (run[0], run[-1])) if self.way == "split" else f"to {run[-1][0]},{run[-1][1]}"
                out.append((one, by or ends))
        return out


    def bends(self, cid, item, word, held):
        """layings() of a line of a BENT page over the letters `held` {square: those it may be}, or None: too many, or no count."""
        n, at = len(word) if word else self.count[cid], self.at[cid]
        if not n:
            return None
        near = {sq: said for sq, said in held.items() if max(abs(sq[0] - at[0]), abs(sq[1] - at[1])) < n}
        key = cid, word, frozenset((sq, frozenset(said)) for sq, said in near.items())
        if key not in self.bent:
            runs = open_grid.bent_runs(item.get("way", self.way), at, n, self.squares, self.puzzle.get("bars"), open_grid.square_of(item, "ends"),
                                       (lambda k, sq: sq not in near or word[k] in near[sq]) if word else None)
            laid, seen = [], set()
            for run in runs or ():
                one = dict(zip(run, word or ANY * n))
                # two paths that put the same letters in the same squares are one
                if not word or (same := frozenset(one.items())) not in seen:
                    laid.append((one, "by " + " ".join(f"{x},{y}" for x, y in run)))
                    if word:
                        seen.add(same)
            self.bent[key] = None if runs is None else laid
        return self.bent[key]


class Board:
    """What each line may still be: `can[line]` its layings, `letters[square]` the letters it may hold (None: any)."""

    def __init__(self, page, known, tiled):
        self.page, self.can, self.tilings = page, {}, []
        if page.way in open_grid.BENT:
            self.bend(known)
            return
        for cid, item in page.lines:
            if (laid := page.layings(cid, item, known.get(cid))) is not None:
                self.can[cid] = laid
        self.tilings = tilings(page, self.can) if tiled else []

    def bend(self, known):
        """Lay the lines of a BENT page: those with few paths first, whose letters then leave the others fewer."""
        held = {}
        for cid, word in known.items():
            held.setdefault(self.page.at[cid], []).append({word[0]})
        held = {sq: set.intersection(*said) for sq, said in held.items()}
        while True:
            more = {cid: laid for cid, item in self.page.lines if cid not in self.can
                    and (laid := self.page.bends(cid, item, known.get(cid), held)) is not None}
            if not more:
                return
            self.can = self.settle({**self.can, **more})
            for sq, said in fixed(self.can).items():
                held[sq] = held[sq] & said if sq in held else said

    def settle(self, can):
        """`can` less the layings that clash with the letters all layings of some other line put down, or that no tiling
        of a row or column has. Raises Clash when a line is left with none."""
        can, tiles, holes = dict(can), self.tilings, self.page.holes
        while True:
            letters = fixed(can, holes)
            was = sum(map(len, can.values()))
            for cid, laid in can.items():
                can[cid] = [(one, by) for one, by in laid
                            if all(ch == ANY or sq not in letters or ch in letters[sq] for sq, ch in one.items())]
            ways = {cid: {by for _, by in laid} for cid, laid in can.items()}
            kept = []
            for axis, rows in tiles:
                ends = {"across": {"left", "right"}, "down": {"up", "down"}}[axis]
                fits = [t for t in rows["tilings"] if all(by in ways[cid] for cid, by in t.items())
                        and all(cid in t for cid in rows["lines"] if ways[cid] <= ends)]
                if not fits:
                    raise Clash
                kept.append((axis, {**rows, "tilings": fits}))
                for cid in rows["lines"]:
                    ways[cid] = {by for by in ways[cid] if by not in ends} | {t[cid] for t in fits if cid in t}
            tiles = kept
            if tiles:
                can = {cid: [(one, by) for one, by in laid if by in ways[cid]] for cid, laid in can.items()}
            if not all(can.values()):
                raise Clash
            if sum(map(len, can.values())) == was:
                return can

    def shave(self, can, until):
        """`can` less every laying that leads to a clash when it is taken alone; what time allows of it."""
        can = self.settle(can)
        again = True
        while again and time.monotonic() < until:
            again = False
            for cid in sorted(can, key=lambda c: len(can[c])):
                for one in can[cid] if len(can[cid]) > 1 else ():
                    if time.monotonic() >= until:
                        return can
                    try:
                        self.settle({**can, cid: [one]})
                    except Clash:
                        can = self.settle({**can, cid: [o for o in can[cid] if o is not one]})
                        again = True
                        break
        return can


def fixed(can, holes=frozenset()):
    """{square: the letters it may be} by the lines all of whose layings `can` run through it. Raises Clash where a line has none."""
    letters = {}
    for laid in can.values():
        if not laid:
            raise Clash
        for sq in set(laid[0][0]).intersection(*(one for one, _ in laid[1:])) - holes:
            said = {one[sq] for one, _ in laid}
            if ANY not in said:
                letters[sq] = letters[sq] & said if sq in letters else said
    return letters


def grids(board, can, until, most=2):
    """Up to `most` different grids {square: letter} that hold a laying of every line and fill every square, and whether the
    search ended before `until`."""
    found, whole = [], True

    def go(can):
        nonlocal whole
        if len(found) >= most:
            return
        if time.monotonic() >= until:
            whole = False
            return
        try:
            can = board.settle(can)
        except Clash:
            return
        reach = set().union(*(one for laid in can.values() for one, _ in laid))
        if not reach >= board.page.squares:
            return
        open_ones = [cid for cid, laid in can.items() if len(laid) > 1]
        if not open_ones:
            grid = {sq: ch for laid in can.values() for sq, ch in laid[0][0].items()}
            if grid not in found:
                found.append(grid)
            return
        cid = min(open_ones, key=lambda c: len(can[c]))
        for one in can[cid]:
            go({**can, cid: [one]})
    go(can)
    return found, whole


def tilings(page, can):
    """[("across" or "down", {"lines", "tilings"})] a row and a column: the lines that start in it, and every way
    {line: its direction} some of them fill it, each square once."""
    out = []
    for axis, which, ends in (("across", 1, ("right", "left")), ("down", 0, ("down", "up"))):
        for k in range(page.size[which]):
            squares = {sq for sq in page.squares if sq[which] == k}
            lines = [cid for cid in can if page.at[cid][which] == k]
            pieces = [(cid, by, frozenset(one)) for cid in lines for one, by in can[cid] if by in ends]
            found = []

            def fill(left, used):
                if not left:
                    found.append(dict(used))
                    return
                sq = min(left)
                for cid, by, run in pieces:
                    if sq in run and run <= left and cid not in used:
                        fill(left - run, {**used, cid: by})
            fill(frozenset(squares), {})
            out.append((axis, {"lines": lines, "tilings": found}))
    return out


def stands(page, known, tiled, until=None):
    """The Board and its settled layings for the answers `known`, or None where they clash."""
    try:
        board = Board(page, known, tiled)
        return board, board.shave(board.can, until) if until else board.settle(board.can)
    except Clash:
        return None


def clashing(page, known, tiled, deep):
    """A set of the answers `known` that cannot all stand, none of which can be left out of it."""
    kept = dict(known)
    for cid in known:
        less = {c: w for c, w in kept.items() if c != cid}
        if stands(page, less, tiled, time.monotonic() + deep if deep else None) is None:
            kept = less
    return kept


def sorted_out(page, known, tiled):
    """(the answers that stand together, [each set that clashes], the lines set aside). First the answers whose length is not their
    clue's; then, while the rest clash, a set of them that does, whose member that most sets share goes."""
    good = {cid: w for cid, w in known.items() if not page.count[cid] or page.way == "split" or len(w) == page.count[cid]}
    sets, aside = [], []
    while stands(page, good, tiled) is None:
        # Sets that share no answer but one show which: each is found with a member of the last one left out.
        first = clashing(page, good, tiled, 0)
        if not first:
            return None, sets, aside
        sets.append(first)
        if page.way in open_grid.BENT:
            # Its paths give way to one another, so a set is large. The answers without any one of which the rest stand tell more.
            alone = [cid for cid in first if stands(page, {c: w for c, w in good.items() if c != cid}, tiled)]
            aside.append(alone or list(first))
            for cid in aside[-1]:
                good.pop(cid)
            continue
        blame = {}
        for cid in first:
            rest = {c: w for c, w in good.items() if c != cid}
            left = 0
            while left < 3 and rest and stands(page, rest, tiled) is None:
                if not (more := clashing(page, rest, tiled, 0)):
                    break
                left += 1
                rest = {c: w for c, w in rest.items() if c not in more}
            blame[cid] = left
        worst = min(first, key=blame.get)
        aside.append([c for c in first if blame[c] == blame[worst]])
        for cid in aside[-1]:
            good.pop(cid)
    return good, sets, aside


def pattern(one, letters, n):
    """The letters of a laying in its order, "." for one not known; squares by name where it uses one twice."""
    if len(one) == n:
        return "".join(ch if ch != ANY else letters.get(sq, ".") for sq, ch in one.items())
    return " ".join(f"{x},{y}={letters[x, y]}" for x, y in one if (x, y) in letters) or "no letter known"


def common(ways):
    """The letters that all the patterns `ways`, of one length, have in the same place, "." for any other."""
    return "".join(some[0] if len(set(some)) == 1 else "." for some in zip(*ways))


def report(puzzle, known, seconds=SECONDS):
    """The lines to print."""
    if not open_grid.placeable(puzzle):
        return [f"{puzzle['id']}: its page's rule (openGrid way {open_grid.way_of(puzzle) or 'none'}) gives a line no finite list of "
                "places from a printed number, so this tool has nothing to say of it."]
    page = Page(puzzle)
    if page.way in open_grid.BENT:
        seconds = min(seconds, BENT_SECONDS)
    name = {cid: f"{cid}" + (f" [{item['label']}]" if item.get("label") else "") for cid, item in page.lines}
    if lost := [name[cid] for cid in page.at if not page.at[cid]]:
        return [f"{puzzle['id']}: no square prints the number of {', '.join(lost)}"]
    odd = [cid for cid, w in known.items() if page.count[cid] and page.way != "split" and len(w) != page.count[cid]]
    tiled, until = page.tiled(known), time.monotonic() + seconds
    if tiled and stands(page, {}, True) is None:
        tiled = False
    out = [f"{puzzle['id']}: {len(page.lines)} lines, {len(known)} answers given."]
    if tiled:
        out.append("The counts add up to twice the squares, so each square is taken to be in one across line and one down line.")
        if page.inferred:
            out.append(f"{name[page.inferred]} prints no count; {page.count[page.inferred]} letters are left for it.")
    out += [f"WRONG LENGTH: {name[cid]} {known[cid]} has {len(known[cid])} letters, its clue says {page.count[cid]}" for cid in odd]
    good, sets, aside = sorted_out(page, known, tiled)
    for clash, suspects in zip(sets, aside):
        out.append(f"CONTRADICTION: these cannot all stand: {', '.join(f'{name[c]} {known[c]}' for c in clash)}. "
                   + (f"The other answers speak against {name[suspects[0]]} {known[suspects[0]]}: it is left out below."
                      if len(suspects) == 1 else f"{', '.join(name[c] for c in suspects)}: one of them is wrong, and the other answers "
                      "do not tell which, so all are left out below." if len(suspects) < len(clash) or page.way not in open_grid.BENT else
                      "At least one is wrong, and no single one: all are left out below."))
    if good is None:
        return [*out, "No answers at all fit the printed numbers and counts: a number or a count is misread."]
    board, can = stands(page, good, tiled, until) or (None, None)
    if board is None:
        # Clashes that only a trial of a direction shows: name the answers, setting none aside.
        return [*out, "CONTRADICTION: the answers left clash wherever the lines run, though no small set of them does by itself. "
                "Drop the ones you are least sure of and run again."]
    bent, whole = page.way in open_grid.BENT, None
    if bent and len(good) == len(page.lines) == len(can):
        whole = grids(board, can, max(until, time.monotonic() + seconds))
        if whole[0] and len(whole[0]) == 1 and whole[1]:
            can = {cid: [(one, by) for one, by in laid if all(whole[0][0][sq] == ch for sq, ch in one.items())] for cid, laid in can.items()}
    letters = {}
    for laid in can.values():
        for sq in set(laid[0][0]).intersection(*(one for one, _ in laid[1:])):
            said = {one[sq] for one, _ in laid} - {ANY}
            if len(said) == 1 and all(one[sq] != ANY for one, _ in laid):
                letters[sq] = said.pop()
    out.append("")
    out.append("SETTLED LINES (solved, one way left):")
    for cid, laid in can.items():
        if len(laid) == 1:
            if cid in good:
                out.append(f"  {name[cid]} {good[cid]} {laid[0][1]}")
    if waiting := [cid for cid in good if len(can.get(cid, [])) > 1]:
        out.append("SOLVED, WAY STILL OPEN:")
        out += [f"  {name[cid]} {good[cid]}: " + (f"{len(can[cid])} paths" if len(can[cid]) > SHOWN and bent else
                                                  " or ".join(by for _, by in can[cid])) for cid in waiting]
    if far := [cid for cid in good if cid not in can]:
        out.append(f"SOLVED, TOO MANY PATHS TO LIST YET: {', '.join(f'{name[cid]} {good[cid]}' for cid in far)}")
    cols, rows = page.size
    out.append(f"LETTERS FIXED: {len(letters)} of {len(page.squares)} squares ('.' open, '#' in no light); columns and rows from 0")
    out += ["  " + "".join(letters.get((x, y), "." if (x, y) in page.squares else "#") if len(letters.get((x, y), "")) < 2
                           else f"({letters[x, y]})" for x in range(cols)) for y in range(rows)]
    if every := all(sq in letters for sq in page.squares):
        out.append("Every square has its letter: these rows are the fill's.")
    elif whole and whole[0]:
        out.append("One grid that holds every answer and fills every square" + (
            ":" if len(whole[0]) == 1 and whole[1] else ". Another differs from it at " + " ".join(
                f"{x},{y} ({ch} or {whole[0][1][x, y]})" for (x, y), ch in sorted(whole[0][0].items()) if whole[0][1][x, y] != ch)
            + ", so look at the lines there again:" if len(whole[0]) > 1 else " (the search stopped before it could tell whether there is another):"))
        out += ["  " + "".join(whole[0][0].get((x, y), "#") for x in range(cols)) for y in range(rows)]
    elif whole and whole[1]:
        out.append("No grid holds every answer and fills every square: an answer is wrong.")
    out.append("UNSOLVED LINES, with the pattern of each way left:" if len(good) < len(page.lines) else "Every line is solved.")
    for cid, item in page.lines:
        if cid in good:
            continue
        gave = f" (you gave {known[cid]})" if cid in known else ""
        if cid not in can:
            out.append(f"  {name[cid]}{gave}: " + ("laid only once it is solved" if page.way == "split" else "too many paths to list yet"
                                               if bent and page.count[cid] else "its clue has no count to lay it by"))
        else:
            n = page.count[cid]
            if bent and len(can[cid]) > 1:
                ways = list(dict.fromkeys(pattern(one, letters, n) for one, _ in can[cid]))
                out.append(f"  {name[cid]} ({n}){gave}: {len(can[cid])} paths; " + (
                    " or ".join(ways) if len(ways) <= SHOWN and "." * n not in ways else common(ways) if common(ways).strip(".") else
                    "no letter is in all of them"))
                continue
            out.append(f"  {name[cid]} ({n}){gave}: " + "; ".join(f"{by} {pattern(one, letters, n)}" for one, by in can[cid]))
    if not every and time.monotonic() >= until:
        out.append(f"(stopped after {seconds} seconds: more may follow from these answers)")
    return out


def answers(puzzle, fill):
    """{line: letters} of the answers a fill gives its lines ("3-offgrid"), those marked as guesses too."""
    out = {}
    for cid, _ in groups.off_grid(puzzle):
        said = fill.get(cid)
        if word := az((said.get("answer") if isinstance(said, dict) else said) or ""):
            out[cid] = word
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("puzzle", help="puzzle id")
    ap.add_argument("--fill", help='the fill file so far: {"3-offgrid": {"answer": ...}} or lines 3-offgrid|ANSWER|definition')
    ap.add_argument("--without", nargs="+", default=[], metavar="LINE", help="lines of the fill to leave out, to try a doubt")
    args = ap.parse_args()
    puzzle = read_puzzle_view(resolve_puzzle(args.puzzle))
    if "openGrid" not in puzzle:
        raise SystemExit(f"{args.puzzle} prints its lights: its packet has the crossings (tools/solve_packet.py)")
    fill = {}
    if args.fill:
        import apply_solution
        fill = apply_solution.read_fill(Path(args.fill).read_text(encoding="utf-8"))
        if not isinstance(fill, dict):
            raise SystemExit("--fill holds " + json.dumps(fill)[:40] + ", not entries")
    print("\n".join(report(puzzle, {cid: w for cid, w in answers(puzzle, fill).items() if cid not in args.without})))


if __name__ == "__main__":
    main()
