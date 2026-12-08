"""Every way a list of answers fills a grid, by constraint propagation.

A light's domain is the answers that could stand in it, as a bit mask. Two
lights that cross keep only the answers whose letters there agree; an answer
only one light can take goes in it; a light down to one answer takes it from
the rest. What is left is branched on, smallest domain first. A real puzzle's
search ends in a few dozen nodes where a plain backtracker ran past 200,000.
"""
import collections
import functools

import reconstruct_grid as rg

MAX_NODES = 20_000


class Shape:
    """A grid's lights, in printed order, and where they cross: `cross[i]` is
    [(place in light i, light j, place in light j)]."""

    def __init__(self, grid):
        self.grid = tuple(grid)
        cells = rg.light_cells(list(grid))
        self.lights = sorted(cells)
        self.cells = [cells[k] for k in self.lights]
        self.lengths = [len(c) for c in self.cells]
        self.sizes = collections.Counter(self.lengths)
        at = collections.defaultdict(list)
        for i, run in enumerate(self.cells):
            for p, c in enumerate(run):
                at[c].append((i, p))
        self.cross = [[] for _ in self.cells]
        for pair in at.values():
            if len(pair) == 2:
                (i, p), (j, q) = pair
                self.cross[i].append((p, j, q))
                self.cross[j].append((q, i, p))


@functools.lru_cache(maxsize=4096)
def shape(grid):
    return Shape(grid)


def transpose(grid):
    return tuple("".join(r) for r in zip(*grid))


def turned(grid, fill):
    """The fill of the grid's transpose that `fill` is, {light: index}."""
    sh, over = shape(tuple(grid)), shape(transpose(grid))
    at = {(light[1], run[0]): fill[light] for light, run in zip(sh.lights, sh.cells)}
    return {light: at["down" if light[1] == "across" else "across", run[0][::-1]]
            for light, run in zip(over.lights, over.cells)}


class Words:
    """The answers by length, and by the letter at each place of each length."""

    def __init__(self, words):
        self.words = list(words)
        self.sizes = collections.Counter(map(len, self.words))
        self.of_length = collections.defaultdict(int)
        letters = collections.defaultdict(lambda: collections.defaultdict(int))
        for j, w in enumerate(self.words):
            self.of_length[len(w)] |= 1 << j
            for p, ch in enumerate(w):
                letters[len(w), p][ch] |= 1 << j
        self.letters = {k: dict(v) for k, v in letters.items()}


def _bits(mask):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def _propagate(sh, ws, dom, queue):
    """Narrow `dom` in place from the lights in `queue`; False on a dead end."""
    lengths, letters = sh.lengths, ws.letters
    queue = set(queue)
    while True:
        while queue:
            i = queue.pop()
            di, n = dom[i], lengths[i]
            if not di & (di - 1):               # one answer: no other light's
                for k, m in enumerate(lengths):
                    if m == n and k != i and dom[k] & di:
                        dom[k] &= ~di
                        if not dom[k]:
                            return False
                        queue.add(k)
            for p, j, q in sh.cross[i]:
                theirs = letters[lengths[j], q]
                ok = 0
                for ch, mask in letters[n, p].items():
                    if mask & di and ch in theirs:
                        ok |= theirs[ch]
                if dom[j] & ~ok:
                    dom[j] &= ok
                    if not dom[j]:
                        return False
                    queue.add(j)
        # An answer with one light left is that light's.
        for n in sh.sizes:
            idx = [k for k, m in enumerate(lengths) if m == n]
            once = twice = 0
            for k in idx:
                twice |= once & dom[k]
                once |= dom[k]
            if once != ws.of_length[n]:
                return False                    # an answer no light can take
            lone = once & ~twice
            for k in idx:
                hit = dom[k] & lone
                if hit and hit != dom[k]:
                    if hit & (hit - 1):
                        return False            # two answers, one light
                    dom[k] = hit
                    queue.add(k)
        if not queue:
            return True


def fills(grid, words, limit=2, max_nodes=MAX_NODES, known=None):
    """Up to `limit` ways `words` fill the grid's lights, one each, crossings
    agreeing and the `known` ({index: light}) where they belong, as {light:
    index in words}; None when the search ran out."""
    sh = shape(tuple(grid))
    ws = words if isinstance(words, Words) else Words(words)
    if sh.sizes != ws.sizes:
        return []
    dom = [ws.of_length[n] for n in sh.lengths]
    for j, light in (known or {}).items():
        if light not in sh.lights:
            return []
        dom[sh.lights.index(light)] &= 1 << j
    if not all(dom):
        return []
    out, nodes = [], 0
    stack = [(dom, range(len(dom)))]
    while stack:
        dom, queue = stack.pop()
        nodes += 1
        if nodes > max_nodes:
            return None
        if not _propagate(sh, ws, dom, queue):
            continue
        best = None
        for i, d in enumerate(dom):
            if d & (d - 1):
                size = d.bit_count()
                if best is None or size < best[0]:
                    best = size, i
        if best is None:
            out.append({k: d.bit_length() - 1 for k, d in zip(sh.lights, dom)})
            if len(out) >= limit:
                return out
            continue
        i = best[1]
        for j in _bits(dom[i]):
            new = list(dom)
            new[i] = 1 << j
            stack.append((new, (i,)))
    return out
