#!/usr/bin/env python3
"""Recover a barred crossword's bars from its numbered answers.

A barred grid has no black squares: every cell holds a letter, and thick
bars between cells end the lights. Numbering still runs row-major over the
cells where a light starts, so the numbers and the answers pin the layout
down: number k sits on the k-th light start, its across answer runs right
from there and its down answer runs down, and wherever an across and a down
light share a cell they must write the same letter.

The search places the numbers in order. Every later light starts at a later
cell and only covers cells at or after its start, so a cell before the next
number that no light covers yet can never be covered. Every cell of a
Mephisto holds a letter, so that cell is a dead end, and the search almost
never branches.

Once the lights are placed the bars follow: two neighbouring cells have a bar
between them exactly when no one light runs through both. A solution is the
`bars` list of the puzzle format: one string per row, a character per cell,
"r" for a bar on its right, "b" for a bar below it, "+" for both, "." for none.
The grid's outer edge is never written.

settle_sizes() is the search for a page that gives the clue list and answers
but neither the picture nor the size: every size is tried, a count may be
misread, and only a list that one grid fits is settled.

from_counts() is the same search without the answers: the clue numbers and
the printed letter counts, with whatever else the page gives (cell numbers,
black squares, the picture's own bars). Numbers and counts alone leave tens
to thousands of grids for most puzzles; the picture settles most of them.

between() is that search held to what two blind readings of the picture agree
on, for a grid they read differently.
"""
import json
import math
from collections import defaultdict
from itertools import product
from az_letters import letters  # an answer's A-Z, accents folded

SIZE = 12


def shape(size):
    """(cols, rows) for a size: a side for a square grid, or (cols, rows)."""
    return (size, size) if isinstance(size, int) else tuple(size)


def lights_by_number(entries):
    """{number: {"across": word, "down": word}}, or None when the list is unusable."""
    out = candidates_by_number(entries)
    if out is None or any(len(c) > 1 for slot in out.values() for c in slot.values()):
        return None
    return {n: {d: c[0] for d, c in slot.items()} for n, slot in out.items()}


def candidates_by_number(entries):
    """{number: {"across": [word, ...], "down": [...]}}: an entry's `answer`, or
    its `answers` where what goes in the grid is one of several (a Listener
    whose preamble moves a letter somewhere in the answer). None when unusable."""
    out = {}
    for e in entries:
        words = [letters(w) for w in (e["answers"] if "answers" in e else [e.get("answer")])]
        words = list(dict.fromkeys(words))
        if not words or any(len(w) < 2 or len(w) != len(words[0]) for w in words):
            return None
        slot = out.setdefault(e["number"], {})
        if e["direction"] in slot:
            return None
        slot[e["direction"]] = words
    return out


class _Walk:
    """The search: every grid that prints this clue list, square by square.

    `slots` is [(number, [(across, down), ...])] in printed order: the lights
    the number may start, each None or {length: [word, ...] or None}. Known
    words are written into the grid as they are placed, so two that disagree
    on a shared square die there; a light with only a length writes nothing.

    The state is the sides between squares: open, barred or not yet decided.
    A square decides its right and lower side, its other two being decided
    before it, so the walk always knows which lights run through the square it
    is on. It must start the next number's lights or lie in one already begun;
    a direction in which it does neither is an unchecked square there, shut on
    both sides. Placing a light opens the sides within it and shuts its ends.

    `turn` asks for a grid that a half turn leaves alone. Writing a side then
    writes its twin, so the square opposite the one just decided is decided
    too, and the numbers are also counted down from the last square: the
    search is squeezed from both ends of the list and is over at the middle.

    `cost` is {side: (open, barred)}, what each reading of a side costs, and
    `limit` the most a grid may cost: a branch past it is dropped, so the
    grids found are all those within the limit. A page may leave a run of two
    squares unnumbered and unclued: the list has no light there and the grid is
    written with the run shut (listener_grid.closed), so a bar between two
    squares both alone in its direction costs nothing where the picture shows
    none, once per pair. `linked` is [([(slot, 0 across or 1 down), ...], total)]:
    lights whose lengths must add up. `stopped` says that `cap` or
    `max_nodes` ended the search before it had seen everything."""

    OPEN, BARRED = 0, 1

    def __init__(self, slots, cols, rows, turn=False, black=(), at=None,
                 cost=None, limit=None, linked=(), cap=2, max_nodes=None):
        self.slots, self.cols, self.rows, self.turn = slots, cols, rows, turn
        self.n = n = cols * rows
        self.black = [c in black for c in range(n)]
        self.at = at or {}
        self.where = {num: c for c, num in self.at.items()}
        self.cost, self.limit, self.linked = cost, limit, linked
        self.cap, self.max_nodes = cap, max_nodes
        self.nodes, self.capped, self.over, self.spent = 0, False, False, 0
        self.found = []
        self.trail = []
        self.letters = [None] * n
        self.chosen = []
        # Whether a decided square is alone in each direction.
        self.lone = [[False] * n, [False] * n]
        # Side c is the one right of square c, side n + c the one below it;
        # the grid's outer edge is side 2n, and it and a black square's sides
        # are shut from the start.
        edge = 2 * n
        self.side = [None] * edge + [self.BARRED]
        self.paid = [False] * (edge + 1)
        self.right = [c if (c + 1) % cols else edge for c in range(n)]
        self.left = [c - 1 if c % cols else edge for c in range(n)]
        self.below = [n + c if c + cols < n else edge for c in range(n)]
        self.above = [n + c - cols if c >= cols else edge for c in range(n)]
        self.twin = [None] * (edge + 1)
        for c in range(n):
            self.twin[self.right[c]] = self.left[n - 1 - c]
            self.twin[self.below[c]] = self.above[n - 1 - c]
        for c in range(n):
            if self.black[c]:
                for s in (self.right[c], self.left[c], self.below[c], self.above[c]):
                    self.side[s] = self.BARRED
        # Unchecked squares left to find in each direction: a square is in a
        # light or alone, so the lengths say how many are alone. Exact when
        # every length is known (`exact`), else the most there can be.
        white = n - sum(self.black)
        least, self.exact = [0, 0], [True, True]
        for _, options in slots:
            for d in (0, 1):
                some = [min(o[d]) if o[d] else 0 for o in options]
                least[d] += min(some)
                if len(options) > 1 or any(o[d] and len(o[d]) > 1 for o in options):
                    self.exact[d] = False
        self.alone = [white - least[0], white - least[1]]

    def run(self):
        """Search; self.found is [([start square per slot], {(number,
        direction): (length, word)}, sides, cost)]."""
        if min(self.alone) >= 0:
            self._go(0, 0, len(self.slots), [])
        return self

    @property
    def stopped(self):
        return self.capped or self.over

    def _set(self, s, value, owed=False):
        """Decide side s. `owed` leaves its cost to _owing: a square alone
        shuts it before the next square says whether the two are a pair."""
        now = self.side[s]
        if now is not None:
            return now == value
        for t in {s, self.twin[s]} if self.turn else (s,):
            self.side[t] = value
            self.trail.append(t)
            if self.cost and not owed:
                self.spent += self.cost.get(t, (0, 0))[value]
                self.paid[t] = True
        return self.limit is None or self.spent <= self.limit

    def _undo(self, mark):
        while len(self.trail) > mark:
            t = self.trail.pop()
            if t < 0:
                self.letters[~t] = None
            else:
                if self.cost and self.paid[t]:
                    self.spent -= self.cost.get(t, (0, 0))[self.side[t]]
                    self.paid[t] = False
                self.side[t] = None

    def _owing(self, c, lone):
        """What square c adds to the cost once it is known not to be alone:
        the bar a square alone before it left owed. Within the limit?"""
        owed = 0
        for d, before, step in ((0, self.left, 1), (1, self.above, self.cols)):
            s = before[c]
            if lone[d] or s == 2 * self.n or self.black[c - step] or not self.lone[d][c - step]:
                continue
            for t in {s, self.twin[s]} if self.turn else (s,):
                if not self.paid[t]:
                    owed += self.cost.get(t, (0, 0))[self.BARRED]
        return owed

    def _total(self):
        """The whole grid's cost, its shut pairs excused."""
        total = 0
        for before, after, step in ((self.left, self.right, 1), (self.above, self.below, self.cols)):
            excused = set()
            for c in range(self.n):
                s = after[c]
                if s == 2 * self.n or self.side[s] is None:
                    continue
                price = self.cost.get(s, (0, 0))[self.side[s]]
                if (price and self.side[s] == self.BARRED and before[c] not in excused
                        and self.side[before[c]] == self.BARRED
                        and not self.black[c + step] and self.side[after[c + step]] == self.BARRED):
                    excused.add(s)
                    price = 0
                total += price
        return total

    def _place(self, c, d, length, word):
        """Run a light of this length from c: its sides opened, its end shut."""
        step, after = ((1, self.right), (self.cols, self.below))[d]
        room = self.cols - c % self.cols if d == 0 else self.rows - c // self.cols
        if length > room:
            return False
        for i in range(length):
            q = c + i * step
            if not self._set(after[q], self.OPEN if i + 1 < length else self.BARRED):
                return False
            if word:
                if self.letters[q] is None:
                    self.letters[q] = word[i]
                    self.trail.append(~q)
                elif self.letters[q] != word[i]:
                    return False
        return True

    def _starts(self, c, k, j):
        """[(across, down) or None] square c may start, None being nothing."""
        printed = self.at.get(c)
        if k < j:
            num, options = self.slots[k]
            if (printed is None or printed == num) and self.where.get(num, c) == c:
                yield from options
        if printed is None:
            yield None

    def _ways(self, light, after, inside):
        """[(length, word, side)] square c may go on in one direction: a light
        to place from it, or the side after it to open or shut. A light of any
        length is grown square by square, each choice made where the next
        square can refuse it, not the whole length guessed at its start."""
        if light and len(light) > 1 and None in light.values():
            return [(0, None, self.OPEN)]
        if inside and self.side[after] is None:
            return [(0, None, self.OPEN), (0, None, self.BARRED)]
        return [(size, word, None) for size, word in _spellings(light)]

    def _tail(self, t, k, j):
        """Match the square t, all of whose sides are known, to the last
        number still unmatched: the new j, or None when it cannot be."""
        lengths = []
        for before, after, step in ((self.left, self.right, 1), (self.above, self.below, self.cols)):
            size, q = 0, t
            if self.side[before[t]] == self.BARRED and self.side[after[t]] == self.OPEN:
                size = 1
                while self.side[after[q]] == self.OPEN:
                    q += step
                    size += 1
            lengths.append(size)
        if not any(lengths):
            return None if t in self.at else j
        if j <= k:
            return None
        num, options = self.slots[j - 1]
        if self.at.get(t, num) != num or self.where.get(num, t) != t:
            return None
        fits = any(all(size in o[d] if o[d] else not size for d, size in enumerate(lengths))
                   for o in options)
        return j - 1 if fits else None

    def _go(self, c, k, j, place):
        """Decide square c on; slots k..j-1 are still unmatched."""
        n = self.n
        while c < n and self.black[c]:
            c += 1
        if c >= n or (self.turn and 2 * c >= n):
            if k == j and not any(a and e for a, e in zip(self.alone, self.exact)):
                self._keep(place)
            return
        left = n - 2 * c if self.turn else n - c
        if j - k > left or sum(a for a, e in zip(self.alone, self.exact) if e) > left:
            return
        in_a = self.side[self.left[c]] == self.OPEN
        in_d = self.side[self.above[c]] == self.OPEN
        for start in self._starts(c, k, j):
            across, down = start or (None, None)
            if (across and in_a) or (down and in_d):
                continue
            lone_a, lone_d = not (across or in_a), not (down or in_d)
            if lone_a and lone_d:
                continue
            for a_len, a_word, a_side in self._ways(across, self.right[c], in_a):
                for d_len, d_word, d_side in self._ways(down, self.below[c], in_d):
                    if self.over or self.capped:
                        return
                    self.nodes += 1
                    if self.max_nodes and self.nodes > self.max_nodes:
                        self.over = True
                        return
                    mark = len(self.trail)
                    weight = 2 if self.turn and 2 * c != n - 1 else 1
                    self.alone[0] -= weight * lone_a
                    self.alone[1] -= weight * lone_d
                    self.lone[0][c], self.lone[1][c] = lone_a, lone_d
                    owed = self._owing(c, (lone_a, lone_d)) if self.cost else 0
                    self.spent += owed
                    if (min(self.alone) >= 0
                            and (self.limit is None or self.spent <= self.limit)
                            and (not lone_a or self._set(self.right[c], self.BARRED, True))
                            and (not lone_d or self._set(self.below[c], self.BARRED, True))
                            and (a_side is None or self._set(self.right[c], a_side))
                            and (d_side is None or self._set(self.below[c], d_side))
                            and (not a_len or self._place(c, 0, a_len, a_word))
                            and (not d_len or self._place(c, 1, d_len, d_word))):
                        k2 = k + (start is not None)
                        j2 = self._tail(n - 1 - c, k2, j) if self.turn and 2 * c < n - 1 else j
                        if j2 is not None:
                            if start is not None:
                                place.append(c)
                                self.chosen.append(((a_len, a_word), (d_len, d_word)))
                            self._go(c + 1, k2, j2, place)
                            if start is not None:
                                place.pop()
                                self.chosen.pop()
                    self.alone[0] += weight * lone_a
                    self.alone[1] += weight * lone_d
                    self._undo(mark)
                    self.spent -= owed

    def _adds_up(self):
        """Do the lights of every linked clue come to its printed count?"""
        starts = []
        for c in range(self.n):
            sizes = [0, 0]
            for d, before, after, step in ((0, self.left, self.right, 1),
                                           (1, self.above, self.below, self.cols)):
                q = c
                if self.side[before[c]] != self.OPEN:
                    while self.side[after[q]] == self.OPEN:
                        q += step
                        sizes[d] += 1
            if any(sizes):
                starts.append([size + 1 for size in sizes])
        return all(sum(starts[i][d] for i, d in parts) == total for parts, total in self.linked)

    def _keep(self, place):
        if self.linked and not self._adds_up():
            return
        cost = self._total() if self.cost else 0
        if self.limit is not None and cost > self.limit:
            return
        if len(self.found) >= self.cap:
            self.capped = True
            return
        words = {(self.slots[i][0], d): w for i, pair in enumerate(self.chosen)
                 for d, w in zip(("across", "down"), pair) if w[0]}
        self.found.append((list(place), words, self.side[:2 * self.n], cost))


def _spellings(light):
    """[(length, word or None)] of one light; [(0, None)] of none."""
    if not light:
        return [(0, None)]
    return [(size, w) for size, words in light.items() for w in words or (None,)]


def solve(entries, size=SIZE, cap=2):
    """Every layout (up to `cap`) as {number: cell index}; None when unusable."""
    found = solve_words(entries, size, cap)
    return None if found is None else [place for place, _ in found]


def solve_words(entries, size=SIZE, cap=2):
    """Every fill (up to `cap`) as ({number: cell index}, {(number, direction):
    word}), each light's word one of its candidates; None when unusable."""
    by_number = candidates_by_number(entries)
    if not by_number:
        return None
    slots = [(num, [tuple({len(slot[d][0]): slot[d]} if d in slot else None
                          for d in ("across", "down"))])
             for num, slot in sorted(by_number.items())]
    numbers = [num for num, _ in slots]
    return [(dict(zip(numbers, place)), {k: w for k, (_, w) in words.items()})
            for place, words, _, _ in _Walk(slots, *shape(size), cap=cap).run().found]


#: A rival grid this close to the best (in sides of the picture's reading that
#: speak for one and against the other, as `seen` weighs them) leaves the pick
#: open. Over 34 held Listeners' own pictures (8100 sides) all but six of the
#: misread sides spoke at under 0.7. Two grids printing one clue list differ
#: in two sides at least where every count is known, four when both are half-
#: turn symmetric (60 held grids).
CLEAR = 1.0
#: A picture whose sides disagree with a grid by more than this share of all
#: they say is no evidence for it.
DISAGREES = 0.03
#: How far the picture may speak against a grid no half turn leaves alone. One
#: misprinted or misread count is met by moving one bar of a symmetric grid, so
#: there the counts never outweigh the picture. (25 held Listeners' own
#: pictures, one to three counts spoiled: 232 wrong grids met every number and
#: count, none symmetric, each going against its picture by 0.07 or more.)
DOUBT = 0.05
#: How far one call goes: squares tried over all its searches (about ten
#: seconds), the share of them the count may use when a picture is still to be
#: heard, and grids counted.
MAX_NODES = 400_000
COUNTING = 0.25
MAX_COUNT = 1_000


def picture(grid, bar_ratio=1.5):
    """`seen` for from_counts() off a picture's own reading: `grid` is
    listener_grid.find_grids' dict, whose `sides` are ink widths and `thin`
    the plain rule's. A side as thick as a bar or as thin as a rule says 1, one
    on the line between them nothing (listener_grid.BAR_RATIO)."""
    thin = max(grid["thin"], 1.0)
    out = {}
    for key, width in grid["sides"].items():
        lean = math.log(max(width / thin, 0.01) / bar_ratio) / math.log(bar_ratio)
        out[tuple(json.loads(key)) if isinstance(key, str) else key] = max(-1.0, min(1.0, lean))
    return out


def from_counts(lights, size, printed=None, black=(), seen=None, linked=(), max_nodes=MAX_NODES):
    """The barred grid that prints this clue list, from its numbers and letter
    counts alone: no answers.

    lights   [(number, direction, count)]. `count` None is a light whose
             length the page does not give: an unclued one, one whose printed
             count is not its length, one part of a linked clue. `direction`
             None is a number with no clue read at all: it starts an across
             light, a down one or both.
    size     a side, or (cols, rows).
    printed  {(row, col): number}: cell numbers known for certain.
    black    [(row, col)]: the black squares; every other square is open.
    seen     the picture's own bars, as evidence only: the puzzle format's
             rows ("r", "b", "+", "."), or {(row, col, "r" or "b"): weight},
             above 0 for a bar and below for none (picture() makes one).
    linked   [([(number, direction), ...], count)]: lights sharing one printed
             count, each of them None in `lights`.

    Returns {"status", "rows", "remaining", "more", "turn", "how", "why", "nearest"}:
      status     "settled": `rows` is the grid, in the puzzle format with "#"
                 for a black square. "several": more than one grid prints this
                 list and nothing given picks one clearly. "none": no grid
                 prints it. "doubtful": the one it leaves has no half
                 turn and the picture shows another bar (DOUBT), so a count may
                 be wrong. "stopped": the search was cut off first. "unusable":
                 the list is no clue list, `why` saying where.
      remaining  how many grids print the list; `more` says that is only how
                 many were seen before the count was cut off.
      turn       whether `rows` (or `remaining`) is of the grids a half turn
                 leaves alone. Those are tried first; the rest only when the
                 list has none, or `seen` speaks for one.
      how        "numbers" when one symmetric grid is all there is, "picture"
                 when `seen` picked it from several.
      nearest    the grid `seen` agrees with most of those that print the
                 list, settled or not: where to look for what is wrong with
                 the list, never the answer.

    Every grid counted meets every number and count: `seen` chooses among
    them, or refuses to, and never excuses one."""
    cols, rows = shape(size)
    out = {"status": "unusable", "rows": None, "remaining": 0, "more": False, "turn": False,
           "how": None, "why": None, "nearest": None}
    slots, out["why"] = _slots(lights, cols, rows)
    if out["why"]:
        return out
    n = cols * rows
    at = {r * cols + c: num for (r, c), num in (printed or {}).items()}
    known = [num for num, _ in slots]
    if set(at.values()) - set(known):
        out["why"] = f"the grid prints {min(set(at.values()) - set(known))}, which no clue has"
        return out
    index = {num: i for i, num in enumerate(known)}
    given = {(num, d) for num, d, _ in lights}
    lost = [key for parts, _ in linked for key in parts if key not in given]
    if lost:
        out["why"] = f"{lost[0][0]} {lost[0][1]} is linked and not in the list"
        return out
    ties = [([(index[num], ("across", "down").index(d)) for num, d in parts], total) for parts, total in linked]
    dark = {r * cols + c for r, c in black}
    cost = _cost(seen, cols, rows) if seen else None
    most = DISAGREES * sum(max(pair) for pair in cost.values()) if cost else 0

    left = [max_nodes]

    def walk(turn, share=1.0, cap=MAX_COUNT, **kw):
        got = _Walk(slots, cols, rows, turn=turn, black=dark, at=at, cap=cap, linked=ties,
                    max_nodes=max(1, int(left[0] * share)), **kw).run()
        left[0] -= got.nodes
        return got

    def unsymmetric(grid, how, spent):
        if cost and spent > DOUBT:
            return {**out, "status": "doubtful", "how": None, "nearest": grid,
                    "why": f"no half turn, and the picture speaks against it by {spent:.2f} sides"}
        return {**out, "status": "settled", "how": how, "rows": grid}

    def near(turn):
        """(the grid the picture speaks for or None, whether it is clear, how
        many are as good but for CLEAR)."""
        limit = min(CLEAR, most)
        while True:
            got = walk(turn, cost=cost, limit=limit + 1e-9)
            if got.found or got.stopped:
                break
            if limit >= most:
                return None, True, 0
            limit = min(limit * 2, most)
        if not got.found:
            return None, False, 0
        best = min(f[3] for f in got.found)
        got = walk(turn, cost=cost, limit=best + CLEAR - 1e-6)
        return (min(got.found, key=lambda f: f[3], default=None), len(got.found) == 1 and not got.stopped,
                len(got.found))

    turns = {True} if all(n - 1 - c in dark for c in dark) else set()
    share = COUNTING if cost else 1.0
    count = walk(True, share, cost=cost) if turns else None
    if count and (count.found or count.stopped):
        out.update(turn=True, remaining=len(count.found), more=count.stopped)
        pick, clear = (count.found[0], True) if len(count.found) == 1 and not count.stopped else (None, False)
        out["how"] = "numbers" if pick else None
        if cost and not pick:
            pick, clear, close = near(True)
            out["remaining"] = max(out["remaining"], close)
            out["nearest"] = _rows(pick[2], dark, cols, rows) if pick else None
            out["how"] = "picture" if pick else None
        if pick and clear:
            # A grid with no symmetry that the picture speaks for more: the
            # half turn was a guess, and the wrong one.
            spent = pick[3]
            rival = walk(False, cost=cost, limit=spent - CLEAR, cap=1) if spent >= CLEAR else None
            if not rival or not (rival.found or rival.stopped):
                return {**out, "status": "settled", "rows": _rows(pick[2], dark, cols, rows),
                        "remaining": max(1, out["remaining"])}
            out["why"] = "the picture speaks for a grid that is not symmetric"
        if pick or not cost or not clear:
            out["how"] = None
            out["status"] = "several" if out["remaining"] else "stopped"
            return out
    # No symmetric grid prints the list, or the picture is far from them all.
    count = walk(False, share, cost=cost)
    out.update(turn=False, remaining=len(count.found), more=count.stopped, how=None,
               status="several" if count.found else "stopped" if count.stopped else "none")
    if len(count.found) == 1 and not count.stopped:
        return unsymmetric(_rows(count.found[0][2], dark, cols, rows), "numbers", count.found[0][3])
    if cost and (count.found or count.stopped):
        pick, clear, close = near(False)
        out["remaining"] = max(out["remaining"], close)
        out["nearest"] = _rows(pick[2], dark, cols, rows) if pick else None
        if pick and clear:
            out["remaining"] = max(1, out["remaining"])
            return unsymmetric(out["nearest"], "picture", pick[3])
        elif close:
            out["status"] = "several"
    return out


def between(lights, size, readings, cap=20, max_nodes=MAX_NODES):
    """The barred grid that two or more blind readings of one picture and its
    clue list leave: every side the readings agree on is held to, and the
    numbers and counts decide the rest.

    lights    from_counts' [(number, direction, count)].
    readings  the puzzle format's rows, one per reading, black squares none.

    Returns {"status", "rows", "remaining", "grids", "half_turn", "is_reading", "alone", "why"}:
      status      "settled": one grid holds every agreed side, number and
                  count, no half turn assumed, and a half turn leaves it alone.
                  "look": one grid does and it has no half turn. One wrong
                  count is met by moving one bar beside an unchecked square,
                  which breaks the half turn, so the picture must bear it out.
                  "several", "none", "stopped", "unusable" as from_counts.
      rows        the one grid; a run of two squares every reading leaves
                  open and the list does not number is left open as read.
      grids       every grid that fits, up to `cap`: where they differ is
                  where to look at the picture.
      is_reading  which readings the one grid is, side for side.
      alone       whether it is also the only half-turn grid that prints the
                  list with no reading heard at all.

    This is a proof from the page only as far as the agreed sides are right:
    a reading is never followed for being nearest, and two readings wrong
    alike leave a list no grid prints."""
    cols, rows = shape(size)
    n = cols * rows
    out = {"status": "unusable", "rows": None, "remaining": 0, "grids": [], "half_turn": None,
           "is_reading": [], "alone": False, "why": None}
    slots, out["why"] = _slots(lights, cols, rows)
    if out["why"]:
        return out
    if any(len(read) != rows or any(len(row) != cols or set(row) - set("rb+.") for row in read) for read in readings):
        return {**out, "why": f"a reading is not {cols} by {rows}"}
    votes = [_cost(read, cols, rows) for read in readings]
    seen = {side: price for side, price in votes[0].items() if all(vote[side] == price for vote in votes)}
    got = _Walk(slots, cols, rows, cost=seen, limit=0, cap=cap, max_nodes=max_nodes).run()
    grids = []
    for _, _, sides, _ in got.found:
        # An agreed side the walk shut for nothing is inside a run of two the page leaves unnumbered.
        grids.append([_Walk.OPEN if seen.get(side) == (0, 1) else shut for side, shut in enumerate(sides)])
    out.update(remaining=len(grids), grids=[_rows(sides, (), cols, rows) for sides in grids])
    if got.over or len(grids) != 1:
        return {**out, "status": "stopped" if got.over else "several" if grids else "none"}
    sides, = grids
    turned = all(sides[c] == sides[n - 2 - c] for c in range(n - 1) if (c + 1) % cols) and \
        all(sides[n + c] == sides[2 * n - 1 - cols - c] for c in range(n - cols))
    free = _Walk(slots, cols, rows, turn=True, max_nodes=max_nodes).run() if turned else None
    return {**out, "status": "settled" if turned else "look", "rows": out["grids"][0], "half_turn": turned,
            "is_reading": [i for i, read in enumerate(readings) if tuple(read) == out["grids"][0]],
            "alone": bool(free and len(free.found) == 1 and not free.stopped),
            "why": None if turned else "the one grid that fits has no half turn"}


#: How far one settle_sizes() call goes: squares tried over every size and every reading of the counts.
SETTLE_NODES = 100_000
#: Lights whose answer and count disagree, past which the list is too damaged to settle: each doubles the searches.
MAX_AT_ODDS = 3
#: The shortest light a lost clue is looked for as (_room_for_a_light).
LOST_LIGHT = 3


def settle_sizes(lights, sizes, max_nodes=SETTLE_NODES, whole=False):
    """The one barred grid that holds this clue list, its size not known.

    lights   [(number, direction, count, answer)], `count` or `answer` None
             where the page does not give it.
    sizes    the sizes to try, each a side or (cols, rows).

    A count may be misread, and a list with a wrong count can fit a grid that
    is not the puzzle's. So a grid fits when every answer crosses in it and
    every count but at most one agrees with it, and it is settled only when
    no other grid at any size fits as well: were one count wrong, the true
    grid is among those counted, and a second one leaves the list unsettled.
    Where an answer and its count differ, both are tried: the answer as
    printed, and a light of the count's length whose letters are unknown.
    A clue the page lost whole, its number kept by the other direction, leaves
    a grid with that light shut, so a grid with room for one more light that
    would change no number is not settled either. `whole` says the page itself
    proves no clue is lost, and that last check is not made.

    Returns {"status", "size", "bars", "place", "nodes", "why"}:
      status  "settled": `bars` (the puzzle format's rows), `size` (cols,
              rows) and `place` {number: cell index} are the grid.
              "several": more than one fits, or one with room for a light
              whose clue is lost. "none": none does. "stopped":
              `max_nodes` ran out before every size was searched, whatever
              had been found by then. "unusable": no clue list."""
    out = {"status": "unusable", "size": None, "bars": None, "place": None, "nodes": 0, "why": None}
    given = [(num, d, count, letters(answer or "") or None) for num, d, count, answer in lights]
    if not all(num and d in ("across", "down") for num, d, _, _ in given):
        return {**out, "why": "a light has no number or no direction"}
    odds = [i for i, (_, _, count, word) in enumerate(given) if word and count and len(word) != count]
    if len(odds) > MAX_AT_ODDS:
        return {**out, "why": f"{len(odds)} answers are not of their clues' lengths"}
    readings = []   # the list as read, each count no answer bears out let go in turn
    for by_count in product((False, True), repeat=len(odds)):
        wordless = {i for i, counted in zip(odds, by_count) if counted}
        base = [(num, d, count, None) if i in wordless or not word else (num, d, len(word), word)
                for i, (num, d, count, word) in enumerate(given)]
        loose = [i for i, (_, _, count, word) in enumerate(base) if count and not word]
        readings += [[(*light[:2], None, None) if i == free else light for i, light in enumerate(base)]
                     for free in loose or [None]]
    found, usable = {}, False
    for cols, rows in dict.fromkeys(shape(size) for size in sizes):
        for reading in readings:
            slots, why = _slots([light[:3] for light in reading], cols, rows)
            if why:
                out["why"] = why   # a light longer than this size has room for, or no clue list at any
                continue
            usable = True
            words = {(num, d): word for num, d, _, word in reading if word}
            slots = [(num, [tuple({len(words[num, d]): [words[num, d]]} if (num, d) in words else light
                                  for d, light in zip(("across", "down"), option)) for option in options])
                     for num, options in slots]
            got = _Walk(slots, cols, rows, cap=2, max_nodes=max_nodes - out["nodes"]).run()
            out["nodes"] += got.nodes
            for place, _, sides, _ in got.found:
                found[cols, rows, tuple(sides)] = place
            if len(found) > 1:
                return {**out, "status": "several", "why": "more than one grid fits"}
            if got.stopped or out["nodes"] >= max_nodes:
                return {**out, "status": "stopped", "why": f"the search stopped at {max_nodes} squares"}
    if not found:
        return {**out, "status": "none", "why": "no grid of these sizes fits"} if usable else out
    ((cols, rows, sides), place), = found.items()
    room = None if whole else _room_for_a_light(sides, place, cols, rows)
    if room:
        return {**out, "status": "several", "why": f"one grid fits, with room for {room} whose clue would be lost"}
    return {**out, "status": "settled", "size": (cols, rows), "bars": list(_rows(sides, (), cols, rows)),
            "place": dict(zip(sorted({num for num, *_ in given}), place)), "why": None}


def _room_for_a_light(sides, place, cols, rows):
    """"a down light at square N" where the found grid has room for a light whose clue is lost: LOST_LIGHT squares
    in a row alone in one direction, the first numbered already or after the last that is, so no number changes.
    None where there is none. Barred grids hold many such rows, but a lost clue leaves its light's half-turn twin
    behind: in a grid a half turn leaves alone only a light that is its own twin can be missing."""
    n, last = cols * rows, max(place)
    shut = {"across": [c % cols == cols - 1 or bool(sides[c]) for c in range(n)],
            "down": [c >= n - cols or bool(sides[n + c]) for c in range(n)]}
    turned = all(sides[c] == sides[n - 2 - c] for c in range(n - 1) if (c + 1) % cols) and \
        all(sides[n + c] == sides[2 * n - 1 - cols - c] for c in range(n - cols))
    for d, step in (("across", 1), ("down", cols)):
        for c in range(n):
            if c not in place and c < last:
                continue
            room = cols - c % cols if d == "across" else rows - c // cols
            size = 0
            while size < room and shut[d][c + size * step] and (
                    c + size * step < step or (d == "across" and (c + size) % cols == 0)
                    or shut[d][c + (size - 1) * step]):
                size += 1
            fits = [k for k in range(LOST_LIGHT, size + 1) if not turned or 2 * c + (k - 1) * step == n - 1]
            if fits:
                return f"{'an' if d == 'across' else 'a'} {d} light at square {c}"
    return None


def _slots(lights, cols, rows):
    """(from_counts' lights as _Walk's slots, None), or (None, why not)."""
    by_number = defaultdict(dict)
    for number, direction, count in lights:
        room = {"across": cols, "down": rows, None: 0}[direction]
        if direction in by_number[number]:
            return None, f"{number} {direction or ''} is given twice".replace("  ", " ")
        if count is not None and direction and not 2 <= count <= room:
            return None, f"{number} {direction} has {count} letters and the grid room for {room}"
        by_number[number][direction] = {count: None} if count else dict.fromkeys(range(2, room + 1))
    if not by_number:
        return None, "no lights"
    missing = sorted(set(range(1, max(by_number) + 1)) - set(by_number))
    if missing or min(by_number) < 1:
        return None, "no clue is numbered " + ", ".join(map(str, missing or [1]))
    slots = []
    for number, slot in sorted(by_number.items()):
        across, down = slot.get("across"), slot.get("down")
        options = [(across, down)] if across or down else []
        if None in slot:
            # The clue unread: whatever is not known to start here may.
            any_a = across or dict.fromkeys(range(2, cols + 1))
            any_d = down or dict.fromkeys(range(2, rows + 1))
            options += [o for o in ((any_a, None), (None, any_d), (any_a, any_d))
                        if (o[0] or not across) and (o[1] or not down) and o != (across, down)]
        slots.append((number, options))
    return slots, None


def _cost(seen, cols, rows):
    """{side: (cost of open, cost of barred)} of from_counts' `seen`."""
    if not isinstance(seen, dict):
        seen = {(r, c, s): 1 if row[c] in (s, "+") else -1
                for r, row in enumerate(seen) for c in range(len(row)) for s in "rb"
                if row[c] != "#"}
    out = {}
    for (r, c, s), lean in seen.items():
        if c + 1 < cols if s == "r" else r + 1 < rows:
            out[r * cols + c + (cols * rows if s == "b" else 0)] = (max(lean, 0), max(-lean, 0))
    return out


def _rows(sides, dark, cols, rows):
    """A found grid's sides as the puzzle format's rows. A black square's own
    sides are its edge, never written."""
    n = cols * rows
    out = []
    for r in range(rows):
        line = ""
        for c in range(cols):
            i = r * cols + c
            right = c + 1 < cols and sides[i] and i + 1 not in dark
            below = r + 1 < rows and sides[n + i] and i + cols not in dark
            line += "#" if i in dark else "+" if right and below else "r" if right else "b" if below else "."
        out.append(line)
    return tuple(out)


def solve_unclued(entries, pool, size=SIZE, cap=2):
    """solve_words() for a grid that also holds unclued, unnumbered lights:
    every fill (up to `cap`) as ({number: cell index}, {(number, direction):
    word}, [(word, cell index, direction)]). `pool` is the unclued words, each
    used once (Listener No 3985's eleven thematic entries: the paper numbers
    only the clued lights, so they start on any square, numbered or not).

    The squares are visited in order. Each may take the next number's lights
    and may start a pool word in a direction nothing else starts or runs
    through; after that it must be covered, since no later light reaches
    back to it. None when the clued entries are unusable."""
    by_number = candidates_by_number(entries)
    if not by_number:
        return None
    numbers = sorted(by_number)
    cols, rows = shape(size)
    n = cols * rows
    grid = [None] * n
    runs = {"across": [False] * n, "down": [False] * n}
    step = {"across": 1, "down": cols}
    left = defaultdict(int)
    for w in pool:
        left[letters(w)] += 1
    found, place, words, unclued = [], {}, {}, []
    # Every square is covered once or twice, so the lights' letters fix how
    # many are covered once: a square's cover is final once the walk passes
    # it, and a fill past that many is dead.
    total = sum(len(slot[d][0]) for slot in by_number.values() for d in slot) + \
        sum(len(letters(w)) for w in pool)
    unchecked_left = [2 * n - total]
    if not 0 <= unchecked_left[0] <= n:
        return []

    def fits(c, direction, word):
        r, col = divmod(c, cols)
        if (col + len(word) > cols) if direction == "across" else (r + len(word) > rows):
            return False
        return not any(runs[direction][c + i * step[direction]] for i in range(len(word)))

    def put(c, direction, word):
        """Write word from c; the cells it newly filled, or None on a clash."""
        wrote = []
        for i, ch in enumerate(word):
            q = c + i * step[direction]
            if grid[q] is None:
                grid[q] = ch
                wrote.append(q)
            elif grid[q] != ch:
                for w in wrote:
                    grid[w] = None
                return None
        for i in range(len(word)):
            runs[direction][c + i * step[direction]] = True
        return wrote

    def take(c, direction, word, wrote):
        for i in range(len(word)):
            runs[direction][c + i * step[direction]] = False
        for w in wrote:
            grid[w] = None

    def starts(c, k):
        """[(number or None, {direction: word}, pooled directions)] that may start at c."""
        out = []
        clued = [({}, None)]
        if k < len(numbers):
            num = numbers[k]
            slot = by_number[num]
            for a in slot.get("across") or [None]:
                for d in slot.get("down") or [None]:
                    lights = {dn: w for dn, w in (("across", a), ("down", d)) if w}
                    if all(fits(c, dn, w) for dn, w in lights.items()):
                        clued.insert(len(clued) - 1, (lights, num))
        for lights, num in clued:
            free = [dn for dn in ("across", "down") if dn not in lights]
            options = {dn: [None] + [w for w, k2 in left.items() if k2 and fits(c, dn, w)]
                       for dn in free}
            for a in options.get("across", [None]):
                for d in options.get("down", [None]):
                    if a and d and a == d and left[a] < 2:
                        continue
                    pooled = {dn: w for dn, w in (("across", a), ("down", d)) if w}
                    out.append((num, {**lights, **pooled}, set(pooled)))
        return out

    def go(c, k):
        if len(found) >= cap:
            return
        if c == n:
            if k == len(numbers) and not any(left.values()):
                found.append((dict(place), dict(words), list(unclued)))
            return
        for num, lights, pooled in starts(c, k):
            done = []
            for dn, w in lights.items():
                wrote = put(c, dn, w)
                if wrote is None:
                    break
                done.append((dn, w, wrote))
            else:
                once = runs["across"][c] != runs["down"][c]
                if (runs["across"][c] or runs["down"][c]) and unchecked_left[0] >= once:
                    unchecked_left[0] -= once
                    if num is not None:
                        place[num] = c
                    for dn, w in lights.items():
                        if dn in pooled:
                            left[w] -= 1
                            unclued.append((w, c, dn))
                        else:
                            words[(num, dn)] = w
                    go(c + 1, k + (num is not None))
                    if num is not None:
                        del place[num]
                    for dn, w in lights.items():
                        if dn in pooled:
                            left[w] += 1
                            unclued.pop()
                        else:
                            del words[(num, dn)]
                    unchecked_left[0] += once
            for dn, w, wrote in reversed(done):
                take(c, dn, w, wrote)
            if len(found) >= cap:
                return

    go(0, 0)
    return found


def layout(entries, placement, size=SIZE, words=None):
    """(rows of letters, bars) for one placement from solve(), or from
    solve_words() with the words it chose."""
    if words is None:
        by_number = lights_by_number(entries)
    else:
        by_number = defaultdict(dict)
        for (num, direction), word in words.items():
            by_number[num][direction] = word
    cols, nrows = shape(size)
    n = cols * nrows
    grid = [None] * n
    a_id = [None] * n
    d_id = [None] * n
    for num, p in placement.items():
        for direction, step, ids in (("across", 1, a_id), ("down", cols, d_id)):
            word = by_number[num].get(direction)
            for i, ch in enumerate(word or ""):
                grid[p + i * step] = ch
                ids[p + i * step] = num
    rows = ["".join(grid[r * cols:(r + 1) * cols]) for r in range(nrows)]
    bars = []
    for r in range(nrows):
        line = []
        for c in range(cols):
            i = r * cols + c
            right = c + 1 < cols and (a_id[i] is None or a_id[i] != a_id[i + 1])
            below = r + 1 < nrows and (d_id[i] is None or d_id[i] != d_id[i + cols])
            line.append("+" if right and below else "r" if right else "b" if below else ".")
        bars.append("".join(line))
    return rows, bars
