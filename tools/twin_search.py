#!/usr/bin/env python3
"""reconstruct_grid's search, with the down lights that run on matched to their twins.

The same grids as reconstruct_grid.reconstruct for the same lights, in far
fewer nodes when the clue numbers are lost: book-9057's one grid took 130
million nodes there and takes 3 million here. It stands apart from
reconstruct_grid.py because the scanned editions' read keys cover that file's
code (tools/code_reach.py), so an edit there reads every scan again. The books
and the clues-only derivation, whose lists have no numbers, search here.
"""
import sys

from reconstruct_grid import DEFAULT_LIMIT, DEFAULT_MAX_NODES, WHITE, _Solver, number_gaps, parse_lights, split_words


class TwinSolver(_Solver):
    """_Solver for a 180-degree symmetric grid, refusing a row twins_fit does."""

    def close_row(self, y, ai, di, n, trail):
        self.closing = (di, trail)
        super().close_row(y, ai, di, n, trail)

    def next_row_fits(self, y, lo, hi):
        # close_row asks this last of the tail, once the mirror row's lights are claimed.
        return super().next_row_fits(y, lo, hi) and self.twins_fit(y, *self.closing)

    def twins_fit(self, y, di, trail):
        """Can the down lights still to place, di..dt-1, take the twins of the
        ones that run on below row y?

        Those lights all start in the band, the rows between row y and its
        mirror. One that starts and ends inside it is no longer than the band.
        One that runs out of it is the twin of a light placed from the head
        that ends inside it. So:

          * a light longer than the band IS one of those twins, and the long
            lights and the long twins are the same lights in the same order;
          * a light that starts in one of the band's last rows is a twin too,
            for a light started lower down could not end that soon: so the
            twins there are the list's tail, with nothing between them;
          * every other twin is some light of its length, in order.

        A top row that leaves long lights over with no room for them (one
        light started, five of ten cells left, five rows to go) dies here, not
        after the middle rows have been searched. Where the light is certain
        its answer goes in. The latest light that can take each twin is tried,
        which finds an assignment whenever there is one.
        """
        cols, rows, cells, down = self.cols, self.rows, self.cells, self.down
        left = down[di:self.dt]
        if None in left:
            return True
        mirror, base, twins = rows - 1 - y, y * cols, []
        for x in range(cols):
            if cells[base + x] != WHITE or cells[base + cols + x] != WHITE:
                continue
            top, end = y, y + 1
            while top > 0 and cells[(top - 1) * cols + x] == WHITE:
                top -= 1
            while end + 1 < rows and cells[(end + 1) * cols + x] == WHITE:
                end += 1
            if end < mirror:
                twins.append((rows - 1 - end, cols - 1 - x, end - top + 1))
        twins.sort(reverse=True)
        band = mirror - 1 - y
        soonest = y + min(left, default=0)      # the first row a light yet to start can end in
        d = self.dt - 1
        for ty, tx, length in twins:
            sure = rows - 1 - ty < soonest
            while d >= di and not (down[d] == length and self.reads(d, tx, ty)):
                if sure or down[d] > band:
                    return False
                d -= 1
            if d < di:
                return False
            if (sure or length > band) and self.dwords is not None \
                    and not self.write(self.dwords[d], tx, ty, 0, 1, trail):
                return False
            d -= 1
        return all(down[i] <= band for i in range(di, d + 1))

    def reads(self, d, x, y):
        """Could down light d's answer be read from (x, y), by the letters there?"""
        word = self.dwords[d] if self.dwords is not None else None
        if word is None:
            return True
        letters, i = self.letters, y * self.cols + x
        for ch in word:
            if letters[i] is not None and letters[i] != ch:
                return False
            i += self.cols
        return True


def reconstruct(spec, cols=15, rows=15, limit=DEFAULT_LIMIT, max_nodes=DEFAULT_MAX_NODES, words=None,
                max_black_run=None):
    """reconstruct_grid.reconstruct(spec, ...) of a symmetric grid: the same (solutions, info), fewer nodes."""
    across, down, anum, dnum = parse_lights(spec)
    if not across and not down:
        raise ValueError("no lights given")
    gaps = number_gaps(anum, dnum)
    if gaps:
        return [], {"symmetric": True, "nodes": 0, "truncated": False, "gaps": gaps}
    # The search recurses a few frames per cell; a 23x23 is past the default.
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 10 * cols * rows + 200))
    solver = TwinSolver(across, down, anum, dnum, cols, rows, limit, True, max_nodes, True, split_words(spec, words),
                        max_black_run)
    found = solver.run()
    return found, {"symmetric": True, "nodes": solver.nodes, "steps": solver.steps,
                   "truncated": solver.hit_cap or len(found) >= limit}
