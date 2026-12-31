"""The barred grid a list of answers holds, when the page gives no clue numbers' places and no size.

numbered(across, down) is for a clue list whose record keeps only the printed order (tools/clues_only.py), where
tools/barred_grid.py wants a number on every light: the across answers start in that order along the rows, and so do
the down answers.

The walk takes the squares in reading order and settles what starts at each: nothing, an across, a down or both. Every
square is white and in a light, its two lights agree on its letter, and the grid keeps the half-turn symmetry barred
grids are printed with. Every size up to 15 a side is tried, and a grid is given only when it is the only one at any of
them, the search of all of them finished: a list with a wrong answer or a lost clue fits none, or is refused as several.
"""
from __future__ import annotations

NONE_HOLDS = "no barred grid holds these answers"
MAX_SIDE = 15
MIN_SIDE = 8
#: The least share of a grid's squares that two lights cross in. A list that fits a looser grid proves little.
MIN_CHECKED = 0.5
MAX_NODES = 3_000_000
DIRS = ("across", "down")


class _Stopped(Exception):
    pass


class _Walk:
    def __init__(self, lists, cols, rows, nodes, cap=3):
        self.lists, self.cols, self.rows, self.cap = lists, cols, rows, cap
        self.n, self.nodes, self.budget = cols * rows, 0, nodes
        self.next = [0, 0]
        self.owed = [{}, {}]            # square -> the length the half turn asks of a light starting there
        self.over = [[None] * self.n, [None] * self.n]     # square -> (word index, offset) of the light over it
        self.left = sum(len(w) for words in lists for w in words)      # letters not yet placed
        # Each square has two sides, the light across it and the one down it. The answers leave exactly this many
        # with no light, and the half turn pairs them.
        self.bare = 2 * self.n - self.left
        self.found = []

    def run(self):
        self._at(0)
        return self.found

    def _word(self, d, i):
        return self.lists[d][i]

    def _starts(self, d, c, letter):
        """The words that may start at square c going d, None for no light there."""
        x, y = c % self.cols, c // self.cols
        room = self.cols - x if d == 0 else self.rows - y
        step = 1 if d == 0 else self.cols
        owed = self.owed[d].get(c)
        if owed is None:
            yield None
        i = self.next[d]
        if i == len(self.lists[d]):
            return
        word = self.lists[d][i]
        size = len(word)
        if size > room or owed not in (None, size) or letter not in (None, word[0]):
            return
        if any(self.over[d][c + k * step] is not None for k in range(size)):
            return
        twin = self.n - 1 - (c + (size - 1) * step)
        if twin < c and owed != size:
            return        # its image is behind the walk and holds no such light
        if any(self.owed[d].get(c + k * step) is not None for k in range(1, size)):
            return        # a light the half turn asks for starts inside it
        if twin > c and any(c + k * step == twin for k in range(size)):
            return
        yield i

    def _put(self, d, c, i):
        size, step = len(self._word(d, i)), 1 if d == 0 else self.cols
        self.next[d] += 1
        self.left -= size
        for k in range(size):
            self.over[d][c + k * step] = (i, k)
        twin = self.n - 1 - (c + (size - 1) * step)
        fresh = twin > c and twin not in self.owed[d]
        if fresh:
            self.owed[d][twin] = size
        return size, step, twin if fresh else None

    def _take(self, d, c, done):
        size, step, twin = done
        self.next[d] -= 1
        self.left += size
        for k in range(size):
            self.over[d][c + k * step] = None
        if twin is not None:
            del self.owed[d][twin]

    def _leave(self, d, c):
        """How many bare sides leaving square c with no light going d uses up, its half-turn image's with it; None
        when the image has a light."""
        twin = self.n - 1 - c
        if twin < c:
            return 0 if self.over[d][twin] is None else None
        return 1 + (twin > c)

    def _letter(self, d, c):
        at = self.over[d][c]
        return None if at is None else self._word(d, at[0])[at[1]]

    def _at(self, c):
        self.nodes += 1
        if self.nodes > self.budget:
            raise _Stopped
        if c == self.n:
            if not self.left:
                self._keep()
            return
        above, before = self._letter(1, c), self._letter(0, c)
        for a in [None] if before is not None else list(self._starts(0, c, above)):
            spent = self._leave(0, c) if a is None and before is None else 0
            if spent is None or spent > self.bare:
                continue
            put_a = None if a is None else self._put(0, c, a)
            self.bare -= spent
            across = before if a is None else self._word(0, a)[0]
            if above is None or across is None or above == across:
                for b in [None] if above is not None else list(self._starts(1, c, across)):
                    if across is None and above is None and b is None:
                        continue        # a square in no light
                    also = self._leave(1, c) if b is None and above is None else 0
                    if also is None or also > self.bare:
                        continue
                    put_b = None if b is None else self._put(1, c, b)
                    self.bare -= also
                    self._at(c + 1)
                    self.bare += also
                    if b is not None:
                        self._take(1, c, put_b)
                    if len(self.found) >= self.cap:
                        break
            self.bare += spent
            if a is not None:
                self._take(0, c, put_a)
            if len(self.found) >= self.cap:
                return

    def _keep(self):
        cols, n = self.cols, self.n
        cross, down = self.over
        letters = ["".join(self._letter(0, r + x) or self._letter(1, r + x) for x in range(cols))
                   for r in range(0, n, cols)]
        bars = []
        for r in range(0, n, cols):
            line = ""
            for c in range(r, r + cols):
                right = c + 1 < r + cols and (cross[c] is None or cross[c + 1] is None or cross[c + 1][1] == 0)
                below = c + cols < n and (down[c] is None or down[c + cols] is None or down[c + cols][1] == 0)
                line += "+" if right and below else "r" if right else "b" if below else "."
            bars.append(line)
        placed = [(i, self._word(d, i), c % cols, c // cols, DIRS[d])
                  for c in range(n) for d in (0, 1) if self.over[d][c] is not None and self.over[d][c][1] == 0
                  for i in [self.over[d][c][0]]]
        checked = sum(cross[c] is not None and down[c] is not None for c in range(n)) / n
        self.found.append({"letters": letters, "bars": bars, "placed": placed, "checked": checked,
                           "room": self._room()})

    def _room(self):
        """Whether one light could stand where none does, its clue lost. The half turn asks every light but one across
        the grid's own centre for an image, so a grid short of one light keeps its symmetry only when that is the one."""
        centre = (self.n - 1) / 2
        for d, step, side in ((0, 1, self.cols), (1, self.cols, self.rows)):
            line = [centre + k * step for k in (-1, 0, 1)] if side % 2 else [centre + k * step for k in (-1.5, -.5, .5, 1.5)]
            if (self.rows if d == 0 else self.cols) % 2 and all(self.over[d][round(c)] is None for c in line):
                return True
        return False


def numbered(across, down, max_nodes=MAX_NODES):
    """({"letters", "bars", "placed", "checked"}, None) for the one barred grid the across and down answers hold in
    printed order, else (None, why). `placed` is [(index in its list, word, x, y, direction)] in reading order."""
    lists = [["".join(ch for ch in (w or "").upper() if ch.isalpha()) for w in words] for words in (across, down)]
    if not all(lists) or not all(w for words in lists for w in words):
        return None, "an answer is missing"
    total = sum(len(w) for words in lists for w in words)
    found, left = [], max_nodes
    for cols in range(MIN_SIDE, MAX_SIDE + 1):
        for rows in range(MIN_SIDE, MAX_SIDE + 1):
            size = cols * rows
            if not (1 + MIN_CHECKED) * size <= total <= 2 * size:
                continue
            if max(map(len, lists[0])) > cols or max(map(len, lists[1])) > rows:
                continue
            walk = _Walk(lists, cols, rows, left)
            try:
                found += walk.run()
            except _Stopped:
                return None, f"the search of barred grids ran out of budget ({max_nodes} nodes)" + (
                    " after one grid" if found or walk.found else "")
            left -= walk.nodes
            if len(found) > 1:
                return None, "more than one barred grid holds these answers"
    if not found:
        return None, NONE_HOLDS
    if found[0]["room"]:
        return None, "the barred grid that holds these answers has room for a light whose clue is lost"
    return found[0], None
