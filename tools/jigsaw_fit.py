#!/usr/bin/env python3
"""Fit a jigsaw's answers into the one blocked grid they interlock in.

A jigsaw (`cluesUnplaced`, tools/clues_only.py) prints its clues as one list:
no numbers, no across or down, and here no diagram either (the book page's
grid is not read). Its answers alone place it: this finds every blocked grid
of the given size that

  - is symmetric under a half turn, as every blocked grid in these books is;
  - holds every answer exactly once as a light, across or down, and has no
    other light (every run of two or more white squares is an answer);
  - is connected, and has no white square outside every light.

An answer longer than the grid (book-2025's 23 letters on a 15x15) is a
linked answer: it is split across two lights, its leader reading first.

THE SEARCH IS DETERMINISTIC AND EXHAUSTIVE. It seeds the longest answer across
at every place it fits (on a square grid the transpose, the one symmetry that
keeps answers reading forwards, carries a grid with it down to one with it
across, so nothing is lost). Then it
takes the white square with the fewest ways forward and branches on what runs
through it the other way: nothing (the square is unchecked that way), or an
unused answer at each place its letters agree. Those choices partition what
can follow, so each grid is reached once. A grid and its transpose are one
answer (which way is across is the one thing the answers cannot say); fit()
returns the first found and refuses when two different grids remain.

A jigsaw whose page prints its blank grid (a Guardian Genius) needs no
search for the grid: fit_grid() assigns the answers to that grid's lights.

    python3 tools/jigsaw_fit.py WORD WORD ... [--size 15]
"""
from __future__ import annotations

import sys

MIN_LIGHT = 3        # a split's shorter half: no blocked grid prints a 2-light
DEFAULT_MAX_NODES = 2_000_000
NONE_HOLDS = "no grid holds these answers"     # fit()'s word that its search ended with nothing

ACROSS, DOWN = 0, 1
DIRS = ("across", "down")


class _Budget(Exception):
    pass


class _State:
    """The partial grid. cell: None undecided, '#' block, '?' white of unknown
    letter, or the letter. cover[d]: None undecided, True in an answer that
    way, False unchecked that way."""
    __slots__ = ("cell", "cover", "units", "placed")

    def copy(self):
        s = _State()
        s.cell = self.cell[:]
        s.cover = [self.cover[0][:], self.cover[1][:]]
        s.units = self.units[:]
        s.placed = self.placed[:]
        return s


class Fitter:
    def __init__(self, words, cols=15, rows=15, max_nodes=DEFAULT_MAX_NODES, ring=None):
        self.ring = ring     # {square: letter} the preamble's perimeter gives, else None
        self.cols, self.rows = cols, rows
        self.words = [w.upper() for w in words]
        self.max_nodes = max_nodes
        self.nodes = 0
        self.longest = max(cols, rows)

    # ------------------------------------------------------------ geometry
    def _i(self, x, y):
        return y * self.cols + x

    def _mirror(self, i):
        return len(self._blank) - 1 - i

    def _step(self, d):
        return (1, 0) if d == ACROSS else (0, 1)

    # --------------------------------------------------------- state edits
    def _white(self, s, i, letter):
        """Make square i white (`letter` or '?'), and its half-turn image
        white too. False on a clash."""
        cur = s.cell[i]
        if cur == "#":
            return False
        if letter != "?":
            if cur not in (None, "?") and cur != letter:
                return False
            s.cell[i] = letter
        elif cur is None:
            s.cell[i] = "?"
        m = self._mirror(i)
        if s.cell[m] == "#":
            return False
        if s.cell[m] is None:
            s.cell[m] = "?"
        return True

    def _black(self, s, i):
        for j in (i, self._mirror(i)):
            if s.cell[j] not in (None, "#"):
                return False
            s.cell[j] = "#"
        return True

    def _neighbours(self, i, d):
        x, y = i % self.cols, i // self.cols
        dx, dy = self._step(d)
        out = []
        for sgn in (-1, 1):
            nx, ny = x + sgn * dx, y + sgn * dy
            if 0 <= nx < self.cols and 0 <= ny < self.rows:
                out.append(self._i(nx, ny))
        return out

    def _unchecked(self, s, i, d):
        """Square i has no light running direction d through it."""
        if s.cover[d][i] is not None:
            return s.cover[d][i] is False
        if s.cover[1 - d][i] is False:      # a white square in no light
            return False
        for j in self._neighbours(i, d):
            if not self._black(s, j):
                return False
        return self._mark_unchecked(s, i, d)

    def _mark_unchecked(self, s, i, d):
        """cover[d][i] = False, refused beside another square unchecked the
        same way in the same light: the books' grids, like grid_fill's
        (MAX_UNCHECKED_RUN), never leave two unchecked squares side by side."""
        s.cover[d][i] = False
        for j in self._neighbours(i, 1 - d):
            if s.cell[j] not in (None, "#") and s.cover[d][j] is False:
                return False
        return True

    def _fits(self, s, word, x, y, d):
        """Cheap test: `word` from (x, y) direction d agrees with the grid."""
        dx, dy = self._step(d)
        n = len(word)
        ex, ey = x + dx * (n - 1), y + dy * (n - 1)
        if x < 0 or y < 0 or ex >= self.cols or ey >= self.rows:
            return False
        for k, ch in enumerate(word):
            i = self._i(x + dx * k, y + dy * k)
            c = s.cell[i]
            if c == "#" or (c not in (None, "?") and c != ch) or s.cover[d][i] is not None:
                return False
        for bx, by in ((x - dx, y - dy), (ex + dx, ey + dy)):
            if 0 <= bx < self.cols and 0 <= by < self.rows:
                c = s.cell[self._i(bx, by)]
                if c not in (None, "#"):
                    return False
        return True

    def _place(self, s, word, x, y, d):
        """Write `word` in; False on a clash (s is then spoiled)."""
        if not self._fits(s, word, x, y, d):
            return False
        dx, dy = self._step(d)
        n = len(word)
        for bx, by in ((x - dx, y - dy), (x + dx * n, y + dy * n)):
            if 0 <= bx < self.cols and 0 <= by < self.rows:
                if not self._black(s, self._i(bx, by)):
                    return False
        for k, ch in enumerate(word):
            i = self._i(x + dx * k, y + dy * k)
            if not self._white(s, i, ch):
                return False
            s.cover[d][i] = True
        return self._settle(s)

    def _settle(self, s):
        """Force what blocks have decided: a white square boxed in one way is
        unchecked that way. False when a white square is boxed in both."""
        changed = True
        while changed:
            changed = False
            for i, c in enumerate(s.cell):
                if c is None or c == "#":
                    continue
                for d in (ACROSS, DOWN):
                    if s.cover[d][i] is None and all(
                            s.cell[j] == "#" for j in self._neighbours(i, d)):
                        if s.cover[1 - d][i] is False or not self._mark_unchecked(s, i, d):
                            return False
                        changed = True
        return True

    # ------------------------------------------------------------ choices
    def _pieces(self, unit):
        """(piece, leftover) for each way unit can go in as one light: whole,
        or (a linked answer) either half of a split."""
        index, word, part = unit
        n = len(word)
        if n <= self.longest and part is None:
            return [((index, 0, word), None)]
        if part is not None:                  # the other half of a split
            return [((index, part, word), None)]
        out = []
        for k in range(max(MIN_LIGHT, n - self.longest), min(self.longest, n - MIN_LIGHT) + 1):
            out.append(((index, 0, word[:k]), (index, word[k:], 1)))
            out.append(((index, 1, word[k:]), (index, word[:k], 0)))
        return out

    def _options(self, s, i, d, stop=None):
        """Every way forward at white square i, direction d: ('none',) or
        ('place', unit position, piece, leftover, x, y)."""
        out = []
        letter = s.cell[i]
        nb = self._neighbours(i, d)
        if s.cover[1 - d][i] is not False and all(s.cell[j] in (None, "#") for j in nb):
            out.append(("none",))
        x0, y0 = i % self.cols, i // self.cols
        dx, dy = self._step(d)
        seen = set()
        for u, unit in enumerate(s.units):
            if unit in seen:          # two identical answers: one branch
                continue
            seen.add(unit)
            for piece, leftover in self._pieces(unit):
                word = piece[2]
                for k, ch in enumerate(word):
                    if letter != "?" and ch != letter:
                        continue
                    x, y = x0 - dx * k, y0 - dy * k
                    if self._fits(s, word, x, y, d):
                        out.append(("place", u, piece, leftover, x, y))
                        if stop is not None and len(out) > stop:
                            return out
        return out

    def _apply(self, s, i, d, opt):
        t = s.copy()
        if opt[0] == "none":
            return t if self._unchecked(t, i, d) and self._settle(t) else None
        _, u, piece, leftover, x, y = opt
        unit = t.units.pop(u)
        if leftover is not None:
            t.units.append(leftover)
        if not self._place(t, piece[2], x, y, d):
            return None
        t.placed.append((piece[0], piece[1], piece[2], x, y, d))
        del unit
        return t

    # ------------------------------------------------------------- search
    def _connected(self, s):
        whites = [i for i, c in enumerate(s.cell) if c not in (None, "#")]
        if not whites:
            return False
        seen, todo = {whites[0]}, [whites[0]]
        while todo:
            i = todo.pop()
            for d in (ACROSS, DOWN):
                for j in self._neighbours(i, d):
                    if j not in seen and s.cell[j] not in (None, "#"):
                        seen.add(j)
                        todo.append(j)
        return len(seen) == len(whites)

    def _rows(self, s):
        return ["".join("#" if c in (None, "#") else c for c in
                        s.cell[y * self.cols:(y + 1) * self.cols]) for y in range(self.rows)]

    def _canonical(self, rows):
        """One key for a grid and its transpose: the only symmetry of the
        square that keeps every answer reading forwards."""
        forms = [rows]
        if self.cols == self.rows and not self.ring:
            forms.append(["".join(r[x] for r in rows) for x in range(self.cols)])
        return min("/".join(f) for f in forms)

    def _search(self, s, found):
        self.nodes += 1
        if self.nodes > self.max_nodes:
            raise _Budget
        # Every undecided way at every white square, fully: the square with
        # the fewest is branched on, and an unused answer that fits at none
        # of them can never go in, so this grid is dead.
        best, reach = None, set()
        for i, c in enumerate(s.cell):
            if c is None or c == "#":
                continue
            for d in (ACROSS, DOWN):
                if s.cover[d][i] is not None:
                    continue
                opts = self._options(s, i, d)
                if not opts:
                    return
                for o in opts:
                    if o[0] == "place":
                        reach.add(s.units[o[1]])
                if best is None or len(opts) < len(best[2]):
                    best = (i, d, opts)
        if best is None:
            if not s.units and self._connected(s):
                rows = self._rows(s)
                key = self._canonical(rows)
                if key not in found:
                    found[key] = (rows, list(s.placed))
            return
        i, d, opts = best
        for opt in opts:
            t = self._apply(s, i, d, opt)
            if t is not None:
                self._search(t, found)
                if len(found) > 1:
                    return

    def run(self):
        """({canonical key: (rows, placed)}, finished). Stops at two grids."""
        self._blank = [None] * (self.cols * self.rows)
        units = [(n, w, None) for n, w in enumerate(self.words)]
        fits = [u for u in units if len(u[1]) <= self.longest]
        if not fits:
            return {}, True
        seed = max(fits, key=lambda u: (len(u[1]), -u[0]))
        rest = [u for u in units if u is not seed]
        found = {}
        n = len(seed[1])
        starts = [(x, y, d)
                  for d in ((ACROSS,) if self.cols == self.rows and not self.ring else (ACROSS, DOWN))
                  for y in range(self.rows) for x in range(self.cols)
                  if (x + n <= self.cols if d == ACROSS else y + n <= self.rows)]
        sys.setrecursionlimit(max(sys.getrecursionlimit(), 4 * len(self.words) * self.cols + 500))
        try:
            for x, y, d in starts:
                s = _State()
                s.cell = self._blank[:]
                s.cover = [self._blank[:], self._blank[:]]
                s.units = rest[:]
                s.placed = []
                if not all(self._white(s, i, ch) for i, ch in (self.ring or {}).items()):
                    return {}, True
                if not self._place(s, seed[1], x, y, d):
                    continue
                s.placed.append((seed[0], 0, seed[1], x, y, d))
                self._search(s, found)
                if len(found) > 1:
                    return found, True
        except _Budget:
            return found, False
        return found, True


def rings(letters, cols, rows):
    """[{square: letter}] each way `letters` run clockwise round the edge from the top left corner: a letter
    on every square, or on every second one, starting in the corner or beside it."""
    edge = ([(x, 0) for x in range(cols - 1)] + [(cols - 1, y) for y in range(rows - 1)]
            + [(x, rows - 1) for x in range(cols - 1, 0, -1)] + [(0, y) for y in range(rows - 1, 0, -1)])
    squares = [y * cols + x for x, y in edge]
    return [dict(zip(squares[start::step], letters))
            for step in (1, 2) if step * len(letters) == len(squares) for start in range(step)]


def fit(words, cols=15, rows=15, max_nodes=DEFAULT_MAX_NODES, ring=None):
    """(rows, placements, None) when the answers interlock in one grid (up to
    the square's symmetries), else (None, None, why). `placements` lists
    (answer index, part, letters, x, y, "across"|"down"), part 0 for an answer
    in one light or a linked answer's leader, 1 for its continuation.

    `ring` (a perimetrical jigsaw) is what reads clockwise round the edge from
    the top left: the grid must show it, which also settles which way is across."""
    # "&" takes a square of its own where the preamble uses ampersands (book-9085).
    words = ["".join(ch for ch in w.upper() if ch.isalpha() or ch == "&") for w in words]
    if not words or not all(words):
        return None, None, "an answer is missing"
    longest = max(cols, rows)
    if any(len(w) > 2 * longest for w in words):
        return None, None, "an answer is too long for two lights of this grid"
    edges = rings(ring, cols, rows) if ring else [None]
    if not edges:
        return None, None, f"the perimeter's {len(ring)} letters fill neither every edge square nor every second one"
    found, finished = {}, True
    for edge in edges:
        grids, ended = Fitter(words, cols, rows, max_nodes, edge).run()
        found.update(grids)
        finished = finished and ended
    if len(found) > 1:
        return None, None, f"{len(found)} different grids hold these answers"
    if not finished:
        return None, None, (f"the search ran out of budget ({max_nodes} nodes)"
                            + (" after one grid" if found else ""))
    if not found:
        return None, None, NONE_HOLDS
    rows_, placed = next(iter(found.values()))
    return rows_, [(n, part, w, x, y, DIRS[d]) for n, part, w, x, y, d in placed], None


def slots(grid):
    """[(x, y, length, "across"|"down")] of a printed grid's lights, in
    reading order: a blocked grid's rows ("#" a block), or a barred one's
    (a puzzle's `bars`: "r" a bar right of the cell, "b" below it, "+" both)."""
    rows, cols = len(grid), len(grid[0])
    white = lambda x, y: 0 <= x < cols and 0 <= y < rows and grid[y][x] != "#"
    def on(x, y, d):
        """Whether the light through (x, y) runs on into the next cell."""
        return white(x, y) and white(x + (d == 0), y + (d == 1)) and grid[y][x] not in ("r+", "b+")[d]
    out = []
    for y in range(rows):
        for x in range(cols):
            for d, (dx, dy) in enumerate(((1, 0), (0, 1))):
                if on(x, y, d) and not on(x - dx, y - dy, d):
                    run = 1
                    while on(x + dx * (run - 1), y + dy * (run - 1), d):
                        run += 1
                    out.append((x, y, run, DIRS[d]))
    return out


def transposes(grid):
    """Whether a blocked grid reads the same with across and down swapped."""
    return all(set(row) <= set(".#") for row in grid) and list(grid) == ["".join(col) for col in zip(*grid)]


def _mirrored(lights, one, other):
    """Whether two fills of a transposing grid's lights are each other's mirror."""
    at = {(x, y, d): placed[:3] for (x, y, _, d), placed in zip(lights, other)}
    return all(at[(y, x, DIRS[d == DIRS[0]])] == placed[:3] for (x, y, _, d), placed in zip(lights, one))


def _unplaceable(words, lights):
    """"; ..." naming what cannot fill the grid for want of a light or an
    answer of its length, so a retry can tell the solver which answers to
    redo. Empty when every length pairs off (the clash is then in the
    letters, which the search alone sees)."""
    if any(len(w) > max(n for _, _, n, _ in lights) for w in words):
        return ""
    have = {}
    for _, _, n, _ in lights:
        have[n] = have.get(n, 0) + 1
    said = {}
    for w in words:
        said.setdefault(len(w), []).append(w)
    out = []
    for n, ws in sorted(said.items()):
        if len(ws) > have.get(n, 0):
            out.append(f"{len(ws)} answers of {n} letters ({', '.join(ws)}) for {have.get(n, 0)} such lights")
    for n, c in sorted(have.items()):
        if c > len(said.get(n, [])):
            out.append(f"{c} lights of {n} letters for {len(said.get(n, []))} such answers")
    return ("; " + "; ".join(out)) if out else ""


#: Most cells of one light that may hold a pair of letters, where a preamble
#: lets several letters share a cell (a cell holds a pair, never more).
MAX_SQUEEZED = 3


def squeezed(word, n):
    """Every way `word` fills n cells with a pair of letters in some cells:
    tuples of n tokens (a letter, or two), each way once."""
    extra = len(word) - n
    if extra < 0 or extra > min(n, MAX_SQUEEZED):
        return []
    out = []

    def go(i, left, tokens):
        if i == len(word):
            if not left:
                out.append(tuple(tokens))
            return
        go(i + 1, left, tokens + [word[i]])
        if left and i + 1 < len(word):
            go(i + 2, left - 1, tokens + [word[i:i + 2]])

    go(0, extra, [])
    return [t for t in out if len(t) == n]


#: Most answers one light may hold where answers share lights (fit_shared).
MAX_SHARING = 3


def fit_shared(words, grid, max_nodes=DEFAULT_MAX_NODES):
    """fit_grid() for answers that run into each other: (placements, None)
    when the answers fill the printed grid's lights one way only, else (None,
    why). A light holds one answer exactly its length, or a chain of up to
    MAX_SHARING shorter answers along it, the first at its start, the last at
    its end, each starting inside the one before (sharing at least one cell,
    the shared letters agreeing) and ending past it: INFLUENCING and INGRATE
    filling 15 cells as INFLUENC[ING]RATE (Genius No 267). Every answer takes
    a light, once. `placements` lists (answer index, 0, letters, x, y,
    direction) per answer, at the answer's own first cell, in slots() order
    then along the light.

    Only for a grid that cannot hold its answers otherwise: fit_grid() calls
    it when the answers have more letters than the lights have cells and no
    preamble rule (squeeze) accounts for the excess."""
    words = ["".join(ch for ch in w.upper() if ch.isalpha()) for w in words]
    if not words or not all(words):
        return None, "an answer is missing"
    lights = slots(grid)
    cells = [[(x + (d == "across") * i, y + (d == "down") * i) for i in range(n)]
             for x, y, n, d in lights]
    letter, used, chosen = {}, set(), [None] * len(lights)
    found, nodes = [], [0]

    def chains(k):
        """Each way light k takes answers: a tuple of (answer index, offset)."""
        n_k, cs = len(cells[k]), cells[k]
        local = {}

        def go(covered, last_start, pieces):
            if covered == n_k:
                yield tuple(pieces)
                return
            if len(pieces) == MAX_SHARING:
                return
            starts = [0] if not pieces else range(last_start + 1, covered)
            for s in starts:
                for n, w in enumerate(words):
                    end = s + len(w)
                    if n in used or end <= covered or end > n_k or any(p[0] == n for p in pieces):
                        continue
                    if not all(letter.get(cs[s + i], local.get(s + i, ch)) == ch
                               and local.get(s + i, ch) == ch for i, ch in enumerate(w)):
                        continue
                    set_ = [s + i for i in range(len(w)) if s + i not in local]
                    for i in set_:
                        local[i] = w[i - s]
                    yield from go(end, s, pieces + [(n, s)])
                    for i in set_:
                        del local[i]

        return go(0, -1, [])

    def walk():
        nodes[0] += 1
        if len(found) > 1 or nodes[0] > max_nodes:
            return
        open_ = [k for k in range(len(lights)) if chosen[k] is None]
        left = [n for n in range(len(words)) if n not in used]
        if not open_:
            if not left and all(f != chosen for f in found):
                found.append(list(chosen))
            return
        # Each open light takes one to MAX_SHARING answers, at least as many
        # letters as it has cells.
        if not (len(open_) <= len(left) <= MAX_SHARING * len(open_)) \
                or sum(len(words[n]) for n in left) < sum(len(cells[k]) for k in open_):
            return
        best = None
        for k in open_:
            cap = None if best is None else len(best[1])
            ways = []
            for way in chains(k):
                ways.append(way)
                if cap is not None and len(ways) >= cap:
                    break
            if best is None or len(ways) < len(best[1]):
                best = (k, ways)
            if not ways:
                return
        k, ways = best
        for way in ways:
            set_ = []
            for n, s in way:
                used.add(n)
                for i, ch in enumerate(words[n]):
                    c = cells[k][s + i]
                    if c not in letter:
                        letter[c] = ch
                        set_.append(c)
            chosen[k] = way
            walk()
            chosen[k] = None
            for n, _ in way:
                used.discard(n)
            for c in set_:
                del letter[c]

    walk()
    if len(found) > 1:
        return None, "the answers fill the printed grid more than one way, sharing lights"
    if nodes[0] > max_nodes:
        return None, f"the search ran out of budget ({max_nodes} nodes), sharing lights"
    if not found:
        return None, "the answers fill no way of the printed grid's lights, even sharing lights"
    out = []
    for way, (x, y, _, d) in zip(found[0], lights):
        for n, s in way:
            out.append((n, 0, words[n], x + (d == "across") * s, y + (d == "down") * s, d))
    return out, None


def needs_sharing(words, grid):
    """Have the answers more letters than the printed grid's lights have
    cells, so that only answers sharing lights (fit_shared) can hold them all?"""
    total = sum(len([ch for ch in w if ch.isalpha()]) for w in words)
    return total > sum(n for _, _, n, _ in slots(grid))


def fit_grid(words, grid, max_nodes=DEFAULT_MAX_NODES, squeeze=False, share=False, cuts=None, mirror=False, deep=False):
    """(placements, None) when the answers fill the printed grid's lights one
    way only, else (None, why). Every light takes one answer, crossings
    agreeing, no answer twice; an answer may take no light (a preamble can
    send one below the grid). An answer longer than every light is a linked
    answer, as fit() reads one: it fills two lights, its leader (the first
    letters) and its continuation (the rest), each at least MIN_LIGHT long and
    both lights of the grid. `placements` lists (answer index, part, letters,
    x, y, direction) per light, in slots() order: part 0 for an answer in one
    light or a linked answer's leader, 1 for its continuation (2 and on for more).

    `cuts` ({answer index: leader lengths}) lets a shorter answer be a linked
    one too, cut only there: a count of several parts ("6 and 6") over a grid
    that gives each part its own light.

    `deep` lets one answer be cut at several of its `cuts`, and only there, over
    three lights or more: JOHN WELLINGTON WELLS, "4,10,5", a light a word.

    `squeeze` (a preamble that lets "more than one letter" share a cell) lets
    an answer longer than its light go in with a pair of letters in some of
    the light's cells; the pair must be the same in a crossing light. Which
    cell holds it only matters where another light crosses, so ways that
    differ elsewhere are one. Such a light's placement reads as its cells
    show it: the first letter of each pair. Strict by default: every answer is exactly as
    long as its light.

    `share` (no preamble rule for the letters' excess) lets answers run into
    each other along a light (fit_shared) where they fill no way of the
    lights otherwise and have more letters than the lights have cells: the
    one way such a grid can hold them all.

    `mirror`: on a grid that reads the same with across and down swapped
    (transposes) every fill has its mirror, so two fills that are each other's
    are taken as one: the one whose across answers, in reading order, come
    first alphabetically. Any other second fill is still refused."""
    words = ["".join(ch for ch in w.upper() if ch.isalpha()) for w in words]
    if not words or not all(words):
        return None, "an answer is missing"
    lights = slots(grid)
    longest = max((n for _, _, n, _ in lights), default=0)
    cells = [[(x + (d == "across") * i, y + (d == "down") * i) for i in range(n)]
             for x, y, n, d in lights]
    count = {}
    for cs in cells:
        for c in cs:
            count[c] = count.get(c, 0) + 1
    # A linked answer's half taken by one light waits here, for the other.
    letter, used, chosen, pending = {}, set(), [None] * len(lights), []
    shown = [None] * len(lights)      # what each chosen light's cells show
    found, nodes = [], [0]

    def tokens_for(k, w, loose):
        """The ways w's letters fill light k's cells, as token tuples, ways
        alike on every crossed cell kept once."""
        n_k = len(cells[k])
        if len(w) == n_k:
            ways = [tuple(w)]
        elif loose and squeeze:
            ways = squeezed(w, n_k)
        else:
            return []
        seen, out = set(), []
        for t in ways:
            if not all(letter.get(c, tok) == tok for c, tok in zip(cells[k], t)):
                continue
            key = tuple(tok for c, tok in zip(cells[k], t) if count[c] > 1)
            if key not in seen:
                seen.add(key)
                out.append(t)
        return out

    def cut_at(k, n, start, w):
        """ways_at's rows for light k taking less than the whole of `w`, a piece of answer n from `start`."""
        ends = sorted({0, len(w)} | {c - start for c in (cuts or {}).get(n, ()) if 0 < c - start < len(w)})
        return [(n, start + a, w[a:b], tuple((n, start + i, w[i:j]) for i, j in ((0, a), (b, len(w))) if i < j), t)
                for a in ends for b in ends if 0 < b - a == len(cells[k]) < len(w)
                for t in tokens_for(k, w[a:b], False)]

    def ways_at(k):
        """(answer index, where the letters start in it, letters, its other pieces, tokens) for light k."""
        n_k = len(cells[k])
        out = []
        for n, w in enumerate(words):
            if n in used:
                continue
            out += [(n, 0, w, (), t) for t in tokens_for(k, w, True)]
            if deep:
                out += cut_at(k, n, 0, w)
                continue
            if not MIN_LIGHT <= n_k <= len(w) - MIN_LIGHT:
                continue
            at = (cuts or {}).get(n, ())
            if len(w) > longest or n_k in at:
                out += [(n, 0, w[:n_k], ((n, n_k, w[n_k:]),), t) for t in tokens_for(k, w[:n_k], False)]
            if len(w) > longest or len(w) - n_k in at:
                out += [(n, len(w) - n_k, w[len(w) - n_k:], ((n, 0, w[:len(w) - n_k]),), t)
                        for t in tokens_for(k, w[len(w) - n_k:], False)]
        for n, part, w in pending:
            out += [(n, part, w, (), t) for t in tokens_for(k, w, False)]
            if deep:
                out += cut_at(k, n, part, w)
        return out

    def walk():
        nodes[0] += 1
        if len(found) > same or nodes[0] > max_nodes:
            return
        open_ = [k for k in range(len(lights)) if chosen[k] is None]
        if not open_:
            if not pending and all(f[0] != chosen for f in found):
                found.append((list(chosen), list(shown)))
            return
        if not deep and any(not any(len(cells[k]) == len(w) for k in open_) for _, _, w in pending):
            return
        best = None
        for k in open_:
            ways = ways_at(k)
            if best is None or len(ways) < len(best[1]):
                best = (k, ways)
            if not ways:
                return
        k, ways = best
        for way in ways:
            n, part, w, others, toks = way
            held, was_used = pending[:], n in used
            set_ = [c for c in cells[k] if c not in letter]
            for c, tok in zip(cells[k], toks):
                letter.setdefault(c, tok)
            if (n, part, w) in pending:
                pending.remove((n, part, w))
            elif was_used:      # a piece of a waiting piece
                pending.remove(next(p for p in pending if p[0] == n and p[1] <= part < p[1] + len(p[2])))
            used.add(n)
            pending.extend(others)
            chosen[k] = (n, part, w)
            shown[k] = "".join(tok[0] for tok in toks)
            walk()
            chosen[k] = None
            pending[:] = held
            if not was_used:
                used.discard(n)
            for c in set_:
                del letter[c]

    same = 2 if mirror and transposes(grid) else 1     # fills to look past before giving up
    walk()
    if same == 2 and len(found) == 2 and nodes[0] <= max_nodes and _mirrored(lights, found[0][0], found[1][0]):
        found = [min(found, key=lambda f: [t for t, light in zip(f[1], lights) if light[3] == "across"])]
    if len(found) > 1:
        return None, "the answers fill the printed grid more than one way"
    if nodes[0] > max_nodes:
        return None, f"the search ran out of budget ({max_nodes} nodes)"
    if not found:
        if share and needs_sharing(words, grid):
            return fit_shared(words, grid, max_nodes)
        return None, "the answers fill no way of the printed grid's lights" + _unplaceable(words, lights)
    # A squeezed answer's cells show the first letter of each pair: the entry
    # the grid holds, the answer itself being the entry's `from`.
    starts = {n: sorted(at for m, at, _ in found[0][0] if m == n) for n, _, _ in found[0][0]}
    return [(n, starts[n].index(start), text, x, y, d)
            for (n, start, _), text, (x, y, _, d) in zip(found[0][0], found[0][1], lights)], None


def main(argv):
    size = 15
    if "--size" in argv:
        at = argv.index("--size")
        size = int(argv[at + 1])
        argv = argv[:at] + argv[at + 2:]
    rows, placed, why = fit(argv, size, size)
    if rows is None:
        print(why, file=sys.stderr)
        return 1
    print("\n".join(rows))
    for p in sorted(placed):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
