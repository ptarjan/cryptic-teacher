#!/usr/bin/env python3
"""The grid of a Canberra Times puzzle whose own grid picture is unread, off the solution the paper printed for it.

The printed solution is the same grid with its letters in: its black squares are the puzzle's, and its letters say
whose solution it is. solution_grid() takes the clue list (file_trove_puzzles' parsed lists) and the puzzle's article
and tries each solution picture on disk that may be its (pictures(): the Solution articles find_solution pairs, the
next days' "Yesterday's solution" zones); grid_off() reads one picture. A grid stands only when all of these hold:

  1. The clue list lies on it as the filer asks of a grid picture: file_trove_puzzles.match() lays every clue on a light of
     its number, direction and count, and at most MOST_LOST lights are left without a counted clue (held_fit). The
     candidates are the picture's own blocks, each cell read with its half-turn mirror, and the one grid the clue list's
     numbers and counts allow near the picture (near_picture): a misread square is mended only so. Two that differ
     give none.
  2. The picture shows that grid: on the lattice fitted to it, all but BLURRED_MISS of its cells are on the right side of one
     cut of their open paper, and its lights hold letters (a blank grid is another day's puzzle).
  3. The letters are this puzzle's: the words the lights' cells read as are linked to their own clues (spelt in them,
     defined by them: linker()) far more often than chance links them to the puzzle's other clues (belongs()). A wrong
     day's solution, even one on the very same grid, answers none of the clues.

The pictures that pass must agree on one grid. Nothing is fetched.
"""
import difflib
import functools
import re
from pathlib import Path

import numpy as np
from PIL import Image

import reconstruct_grid as rg
import trove_grid
import trove_solution_ocr as tso

#: readings(): how many cuts of a picture's cells are tried, and the least and most of a grid's cells that are blocks.
CUTS, BLOCKS = 6, (0.12, 0.5)
#: A picture is searched for a grid (near_picture) only when the clue list's counts, in order, are this much like the
#: lengths of the lights the picture's blocks make (alike()): another day's solution is not searched (12-27, 25 refused puzzles:
#: ten pictures at 0.61-0.97, every other at 0.54 or less).
ALIKE = 0.6
#: near_picture(): the share of a side's cells the blocks read on a lattice fitted blind may be off the grid by; the lattice then
#: fitted to that grid must show it but for tso.BLURRED_MISS cells (shows()).
NEAR_OFF = 1 / 28
#: belongs(): the most likely the links of answers to their own clues may be by chance, and the fewest links that are
#: evidence at all. 12-27, 15 solution pictures against 23 other puzzles' clues each: the least chance 0.08; against their
#: own, 12 of 15 under 0.01.
CHANCE, LEAST_LINKS = 1e-2, 3
#: linker(): the share of the listed words of a light's length its cells may read as better than a word a clue spells.
TOP = 0.002
#: What the paper prints under its last clue, as the OCR runs it into the lists.
FOOTER = re.compile(r"^\W*(?:solutions?\b|yesterday|scribble space)|\b(?:puzzle|crossword|cryptic) tomorrow\b", re.I)


def without_footer(parsed):
    """The clue list `parsed` without the page furniture the OCR ran on under a list ("Solution and another cryptic puzzle
    tomorrow"): a list's last entry when it has no number, no count and those words (FOOTER). A clue in all but words, it
    lies on no light, so no grid fits the list with it."""
    import file_trove_puzzles as filer
    out = filer.Parsed()
    out.shared = list(getattr(parsed, "shared", ()))
    for direction, clues in parsed.items():
        last = clues[-1] if clues else None
        junk = last and not any(last["tokens"]) and not last["enums"] and last["see"] is None and FOOTER.search(last["text"] or "")
        out[direction] = clues[:-1] if junk else clues
    return out


def two_sides(paper):
    """(cut, spread) of an array of cells' open-paper shares: the cut that parts it into two sets furthest (Otsu's, between-set
    variance), and that variance."""
    v = np.sort(paper.ravel())
    n = v.size
    low = np.cumsum(v)[:-1]
    k = np.arange(1, n)
    gap = (v.sum() - low) / (n - k) - low / k
    spread = gap * gap * k * (n - k) / (n * n)
    i = int(spread.argmax())
    return float(v[i] + v[i + 1]) / 2, float(spread[i])


def turned(a):
    """An array of cells turned half round."""
    return a[::-1, ::-1]


def blind_lattice(gray, n, start):
    """(lattice, its cells' open paper) near `start` for a picture whose grid is not known: tso.fitted_lattice's sweep, scored by how
    far the cells part into two sets less how far they differ from their half-turn mirrors, then fitted again to the blocks read
    on it when that leaves no more of them unlike their mirrors. None when no lattice lies on it."""
    table = tso.paper_integral(gray, min(start[2], start[3]))

    def score(lat):
        paper = tso.lattice_papers(table, gray.shape, n, lat)
        return None if paper is None else two_sides(paper)[1] - float(((paper - turned(paper)) ** 2).mean()) / 2
    got = tso.swept_lattice(score, start, n)
    if got is None:
        return None
    paper = tso.lattice_papers(table, gray.shape, n, got[1])
    fit = tso.fitted_lattice(gray, readings(paper)[0][0], start)
    again = fit and tso.lattice_papers(table, gray.shape, n, fit)
    if again is not None and unlike(again) <= unlike(paper):
        return fit, again
    return got[1], paper


def pattern(marks):
    """A cell array of blocks (true) as rows of "#" and "."."""
    return ["".join("#" if x else "." for x in row) for row in marks]


def unlike(paper):
    """The share of a picture's cells that read otherwise than their half-turn mirrors, on the cut that parts them furthest."""
    marks = paper < two_sides(paper)[0]
    return float((marks != turned(marks)).mean())


def readings(paper):
    """[(half-turn symmetric grid, the cells as they are on its cut)] that a picture's cells read as: each cell with its mirror,
    cut where the pairs part furthest and at each of the CUTS widest gaps between them that leave a crossword's share of
    blocks (BLOCKS). Letters printed heavy or light spread the lights' paper, so no one rule finds the cut: the clue list
    says which."""
    both = (paper + turned(paper)) / 2
    v = np.sort(both.ravel())
    lo, hi = (int(share * v.size) for share in BLOCKS)
    wide = sorted(range(lo, hi), key=lambda i: v[i] - v[i + 1])[:CUTS]
    out = {}
    for cut in (two_sides(both)[0], *((v[i] + v[i + 1]) / 2 for i in wide)):
        out.setdefault(tuple(pattern(both < cut)), pattern(paper < cut))
    return [(list(grid), raw) for grid, raw in out.items()]


def picture_gray(path, n, article):
    """The solution picture at `path` as the reader of its kind takes it: a Solution `article`'s grid.jpg whole, else a zone
    framed for an n x n grid (tso.zone_gray)."""
    return np.asarray(Image.open(path).convert("L")) if article else tso.zone_gray(path, n)


def starts(gray, n):
    """The lattices an n x n grid is looked for near in a picture: between the frame's outer rules, and fitted to the rules."""
    out = []
    for tight in (True, False):
        try:
            out.append(tso.lattice(gray, n, tight=tight))
        except (ValueError, TypeError):
            continue
    return out


def shows(gray, grid):
    """((cells of `grid` on the wrong side, the lattice), None) when the solution picture `gray` shows the filled `grid` (the
    module docstring's 2), else (None, why)."""
    n, best = len(grid), None
    for start in starts(gray, n):
        lat = tso.fitted_lattice(gray, grid, start)
        paper = lat and tso.lattice_papers(tso.paper_integral(gray, min(start[2], start[3])), gray.shape, n, lat)
        if paper is None:
            continue
        off = tso.cut_misses(paper, grid)
        if best is None or off < best[0]:
            best = off, lat, paper
    if best is None:
        return None, "no lattice fits the picture"
    off, lat, paper = best
    if off > tso.BLURRED_MISS:
        return None, f"{off} of the picture's cells are not the grid's"
    light = np.array([[ch != "#" for ch in row] for row in grid])
    if (paper[light] < tso.FILLED_PAPER).mean() <= 0.5:
        return None, "the picture's grid is not filled in"
    return (off, lat), None


def linker(gray, grid, lat):
    """linked(light, clue text): whether the clue's own words spell (an anagram, a hidden or reversed word: tso.clue_wordplay)
    a word the light's cells in the picture read as better than all but TOP of the listed words of its length, or define
    (tso.definition_linked) the likeliest one. The cells are read by the cell classifier on lattice `lat`, one letter's
    likelihood each: a print too poor to accept an answer off still ranks the right word among thousands."""
    lts = tso.lights(grid)
    ys, xs = tso.even(lat, len(grid))
    probs = tso.classified({rc: tso.glyph(gray, ys, xs, *rc) for cells in lts.values() for rc in cells})
    ranks = {}
    for key, cells in lts.items():
        words, letters = tso.listed_of(len(cells))
        if not words:
            continue
        score = sum(np.log(np.maximum(probs[rc][letters[:, i]], 1e-12)) for i, rc in enumerate(cells))
        order = np.argsort(-score)
        ranks[key] = {words[i] for i in order[:max(1, int(TOP * len(words)))]}, words[order[0]]
    spelt = functools.lru_cache(maxsize=None)(lambda text, n: frozenset(tso.clue_wordplay(text, n)))
    defined = functools.lru_cache(maxsize=None)(tso.definition_linked)

    def linked(key, text):
        if key not in ranks:
            return False
        near, first = ranks[key]
        return not near.isdisjoint(spelt(text, len(lts[key]))) or defined(first, text)
    return linked


def tail(chances, k):
    """The chance that at least `k` of independent events of `chances` happen."""
    p = np.zeros(len(chances) + 1)
    p[0] = 1.0
    for c in chances:
        p[1:] = p[1:] * (1 - c) + p[:-1] * c
        p[0] *= 1 - c
    return float(p[k:].sum())


def belongs(linked, laid):
    """({"links": how many lights are linked to their own clue, "chance": how likely so many are by chance}, whether that
    proves the solution this clue list's). `linked` is linker's, `laid` file_trove_puzzles.match's map. The chance a light is
    linked to a clue not its own is measured on the puzzle itself, against each other clue, one link in its favour added (so
    a light no other clue is linked to is still no certainty)."""
    clues = {}
    for lid, (text, enum, group) in laid.items():
        if text and enum and not group:
            number, direction = lid.split("-")
            clues[int(number), direction] = text
    own, chances = 0, []
    for key, text in clues.items():
        others = [t for k, t in clues.items() if k != key]
        own += linked(key, text)
        chances.append((1 + sum(linked(key, t) for t in others)) / (2 + len(others)))
    chance = tail(chances, own)
    return {"links": own, "chance": chance}, own >= LEAST_LINKS and chance <= CHANCE


def near_picture(parsed, patterns):
    """(grid, None) or (None, why): the one grid the clue list's numbers and counts allow within NEAR_OFF of the cells of the
    picture's `patterns`, no other allowed grid within NEAR_MARGIN cells more: file_trove_puzzles.rebuild_picture's search, its
    counts left out a direction at a time likewise, not carried on to the grids half unlike the picture (shows() refuses
    them, and the search for one runs for minutes)."""
    import file_trove_puzzles as filer
    n = len(patterns[0])
    cost = filer.near_cost(patterns)
    near = filer.NEAR_UNIT * int(n * n * NEAR_OFF)
    left = filer.NEAR_NODES
    for blank in ((), *filer.UNSURE_STAGES):
        found = {}
        for guess in filer.near_guesses(parsed):
            spec = [(k, d, None if d in blank else length) for k, d, length in filer.clue_spec(guess)]
            try:
                grids, info = rg.reconstruct_near(spec, cost, near + filer.NEAR_UNIT * filer.NEAR_MARGIN, cols=n, rows=n,
                                                  max_nodes=left)
            except ValueError:
                continue
            left -= info["nodes"]
            if info["truncated"] or left <= 0:
                return None, "the search ran out of budget"
            found.update((tuple(g), rg.grid_cost(g, cost)) for g in grids)
        ranked = sorted(found.items(), key=lambda kv: kv[1])
        if not ranked or ranked[0][1] > near:
            continue
        if len(ranked) > 1 and ranked[1][1] < ranked[0][1] + filer.NEAR_UNIT * filer.NEAR_MARGIN:
            return None, "several grids the clue list allows lie near the picture"
        return list(ranked[0][0]), None
    return None, "no grid the clue list allows lies near the picture"


def alike(parsed, grid):
    """How alike (0 to 1) the clue list's counts and the lengths of `grid`'s lights are, each direction's in order, whatever
    their numbers: a misread square moves every number after it, but few lengths."""
    import file_trove_puzzles as filer
    lts = rg.light_cells(grid)
    same = of = 0
    for direction in ("across", "down"):
        asked = [min(map(filer.count, c["enums"]), default=0) for c in parsed[direction]]
        there = [len(cells) for (_, d), cells in lts.items() if d == direction]
        same += sum(b.size for b in difflib.SequenceMatcher(None, asked, there, autojunk=False).get_matching_blocks())
        of += max(len(asked), len(there))
    return same / of if of else 0.0


def fitting(parsed, gray, n):
    """(the n x n grid the clue list lies on that the picture `gray` reads as, None) or (None, why): the module docstring's 1."""
    import file_trove_puzzles as filer
    whys, found = [], {}
    for start in starts(gray, n):
        got = blind_lattice(gray, n, start)
        if got is None:
            continue
        read = readings(got[1])
        fits = [grid for grid, _ in read if not trove_grid.unchecked(grid) and filer.held_fit(parsed, [grid])]
        if not fits:
            like, own, raw = max(((alike(parsed, grid), grid, raw) for grid, raw in read), key=lambda r: r[0])
            if like < ALIKE:
                whys.append((like, f"the picture's grid is not the clue list's (lengths {like:.2f} alike)"))
                continue
            grid, why = near_picture(parsed, [own, raw])
            if grid is None:
                own = filer.match(parsed, own)[1] or "too few of its lights have a counted clue"
                whys.append((like, f"{why} (the picture's own: {own})"))
                continue
            if not filer.held_fit(parsed, [grid]):
                whys.append((like, "too few of the grid's lights have a counted clue"))
                continue
            fits = [grid]
        found.update((tuple(grid), True) for grid in fits)
    if len(found) > 1:
        return None, "the picture reads as two grids the clue list fits"
    return (list(next(iter(found))), None) if found else (None, max(whys)[1] if whys else "no lattice fits the picture")


def grid_off(parsed, path, article=False, answers=True):
    """({"grid": rows of "#" and ".", "misses": the picture's cells off it, "links", "chance": belongs()'s, "answers": {light id:
    word}}, None) for the clue list `parsed` ({"across": [...], "down": [...]}, file_trove_puzzles.clues') off the solution
    picture at `path` (a Solution `article`'s grid.jpg, else a zone of a later crossword's article), or (None, why): see
    the module docstring. The answers are the solution reader's accepted reads (tso.read_zone_answers), left out unless
    `answers` is set: they are no part of the proof, and take most of the time. The clues that lie on the grid are
    without_footer(parsed)'s."""
    import file_trove_puzzles as filer
    parsed = without_footer(parsed)
    whys, got = [], []
    for n in sorted(filer.SIDES, key=lambda n: n != filer.SIDE):
        if got:
            break
        gray = picture_gray(path, n, article)
        grid, why = fitting(parsed, gray, n)
        if grid is not None:
            shown, why = shows(gray, grid)
            if shown:
                got.append((gray, grid, *shown))
                continue
        whys.append(f"{n}x{n}: {why}")
    if not got:
        return None, "; ".join(whys)
    gray, grid, off, lat = got[0]
    proof, ours = belongs(linker(gray, grid, lat), filer.match(parsed, grid)[0])
    if not ours:
        return None, f"its letters do not answer this puzzle's clues ({proof['links']} linked, chance {proof['chance']:.2g})"
    out = {"grid": grid, "misses": off, **proof}
    if answers:
        out["answers"] = {f"{n}-{d}": word for (n, d), word in tso.read_zone_answers(path, grid)[0].items()}
    return out, None


def pictures(puzzle_dir, day, cache=tso.CACHE, articles=None):
    """[(image path, whether it is a Solution article's grid.jpg)] on disk that may be the solution of the puzzle article
    `puzzle_dir` of `day`, the likeliest first: the Solution articles whose words and day allow it (find_solution's rule), then
    the full-scale images and square zones of its paired article and of the articles tso.WIDE_LAGS days after, one whose
    heading names another series left out."""
    articles = articles if articles is not None else tso._articles(cache)
    puzzle_dir = Path(puzzle_dir)
    out = []
    for sday, d, is_solution in articles:
        lag = (sday - day).days
        if is_solution and 0 <= lag <= tso.ZONE_WINDOW and tso.lag_allowed(
                (d / "ocr.txt").read_text(encoding="utf-8", errors="replace")[:600], lag, day):
            out.append((lag, d / "grid.jpg", True))
    pair = tso.solution_pairs(cache).get(f"canberra-{day:%y%m%d}")
    title = tso.article_title(puzzle_dir)
    for sday, d, is_solution in articles:
        lag = (sday - day).days
        if is_solution or d == puzzle_dir or not (lag in tso.WIDE_LAGS or d.name == pair):
            continue
        heading = tso.zone_heading_of(d)
        if heading and not tso.zone_names(heading, title):
            continue
        listed = tso.listed_images(d.name, cache)
        out += [(lag, p, False) for p in listed or [p for p, _ in tso.solution_zones(d, cache)[0]]]
    return [(p, article) for _, p, article in sorted(dict.fromkeys(out), key=lambda t: (not t[2], abs(t[0]), str(t[1])))]


def solution_grid(parsed, puzzle_dir, day, cache=tso.CACHE, articles=None, answers=True):
    """grid_off()'s answer, with "image" (the picture's path), for the one grid the solution pictures on disk of puzzle article
    `puzzle_dir` printed on `day` (a date) give the clue list `parsed`; (None, why) when none does or two differ."""
    tried, got = [], []
    for path, article in pictures(puzzle_dir, day, cache, articles):
        try:
            read, why = grid_off(parsed, path, article, answers)
        except (OSError, ValueError) as e:
            read, why = None, str(e)
        if read:
            got.append({**read, "image": str(path)})
        else:
            tried.append(f"{path.parent.name}/{path.name}: {why}")
    if not got:
        return None, "; ".join(tried) or "no solution picture on disk"
    if any(g["grid"] != got[0]["grid"] for g in got):
        return None, "two solution pictures give the clue list different grids"
    return min(got, key=lambda g: g["chance"]), None
