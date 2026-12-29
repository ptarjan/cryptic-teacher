#!/usr/bin/env python3
# Does tools/barred_grid.py rebuild a barred grid's bars from its numbered
# answers, and only when they pin it down?
#
#     python3 tests/test_barred_grid.py
#
# The bars it returns are published as the grid, so the check is a round trip:
# a hand-built 5x5 barred grid, numbered by reconstruct_grid.light_cells (the
# one numbering function), its answers handed to the solver, and the bars that
# come back must be the bars that went in. A wrong answer must find no grid
# rather than some other one.
import random
import sys

import _path  # puts tools/ on sys.path
import barred_grid as bg
import reconstruct_grid as rg
from _check import got_want_expected_brackets as check, fails


LETTERS = ("ABCDE", "FGHIJ", "KLMNO", "PQRST", "UVWXY")
BARS = ("..r..",
        "b...b",
        ".r.r.",
        "b...b",
        "..r..")
lights = rg.light_cells(BARS)
entries = [{"number": n, "direction": d,
            "answer": "".join(LETTERS[y][x] for y, x in cells)}
           for (n, d), cells in lights.items()]
found = bg.solve(entries, size=5)
rows, bars = bg.layout(entries, found[0], size=5)
wrong = [dict(e, answer=e["answer"][:-1] + "Z") if (e["number"], e["direction"]) == (1, "across")
         else e for e in entries]
# Candidates: 1 across could be its letters or two wrong spellings; the
# crossings keep the right one. Spellings of different lengths are refused.
cand = [dict(e, answers=[e["answer"][::-1], e["answer"], e["answer"][:-1] + "Z"])
        if (e["number"], e["direction"]) == (1, "across") else e for e in entries]
fills = bg.solve_words(cand, size=5)
mixed = [dict(e, answers=[e["answer"], e["answer"] + "Z"]) if e is entries[0] else e for e in entries]
# A grid wider than it is deep (Azed's 13x11): (cols, rows) round-trips, and
# the square that holds as many cells finds nothing.
WIDE = ("ABCDEF", "GHIJKL", "MNOPQR", "STUVWX")
WBARS = ("..r...", "b....b", "...r..", "......")
wide = [{"number": n, "direction": d, "answer": "".join(WIDE[y][x] for y, x in cells)}
        for (n, d), cells in rg.light_cells(WBARS).items()]
wfound = bg.solve(wide, size=(6, 4))
# An unclued, unnumbered light (Listener No 3985's thematic entries): one
# light leaves the list for the pool, the rest renumber in order of their
# start squares, and the search puts it back where it was.
cells = rg.light_cells(WBARS)
starts = {}
for (n, d), cs in cells.items():
    starts.setdefault(cs[0], []).append((n, d))
alone = next(k for k, cs in sorted(cells.items()) if len(starts[cs[0]]) == 1
             and any(c[0] != cs[0][0] or c[1] != cs[0][1] for c in cs))
renum = {n: i + 1 for i, n in enumerate(sorted({n for (n, d) in cells if (n, d) != alone}))}
clued = [dict(e, number=renum[e["number"]]) for e in wide
         if (e["number"], e["direction"]) != alone]
word = next(e["answer"] for e in wide if (e["number"], e["direction"]) == alone)
ufound = bg.solve_unclued(clued, [word], size=(6, 4), cap=3)
y, x = cells[alone][0]

# from_counts: the grid from numbers and letter counts, no answers. Listener
# No 778 (13x11, no symmetry): 11 and 15 across share the printed count (17),
# 23 and 27 down the count (4). Its page leaves seven runs of two unnumbered:
# the grid is written with them shut, and the picture shows them open.
G778 = ("......bbbr...", ".......brr...", ".......+.....", "+...b..b.+...", ".bb.b.b.r..+.",
        "..b...brrr.b.", ".b...bbrr..r.", "r.br...rrb...", "...rr......r.", "rr.bb..+b..+.",
        "r........r...")
OPEN = {(0, 7, "b"), (2, 7, "b"), (5, 6, "b"), (5, 8, "r"), (9, 0, "r")}
TIED = [([(11, "across"), (15, "across")], 17), ([(23, "down"), (27, "down")], 4)]


def sides(rows, shown_open=(), flipped=()):
    """A picture of `rows`: 1 where it shows a bar, -1 where it shows none."""
    out = {}
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            for s in "rb":
                bar = ch in (s, "+") and (y, x, s) not in shown_open
                out[(y, x, s)] = 1 if bar != ((y, x, s) in flipped) else -1
    return out


full = rg.lights_from_grid(G778)
tied = {key for parts, _ in TIED for key in parts}
listed = [(n, d, None if (n, d) in tied else c) for n, d, c in full]
cell_numbers = {cells[0]: n for (n, _), cells in rg.light_cells(G778).items()}
SIZE = (13, 11)
by_cells = bg.from_counts(listed, SIZE, printed=cell_numbers, linked=TIED)
by_picture = bg.from_counts(listed, SIZE, seen=sides(G778, OPEN), linked=TIED)
untied = bg.from_counts(listed, SIZE, printed=cell_numbers)
uncut = bg.from_counts(listed, SIZE, linked=TIED, max_nodes=20_000)
cut = bg.from_counts(listed, SIZE, seen=sides(G778, OPEN), linked=TIED, max_nodes=50)
wrong_count = bg.from_counts([(n, d, 5 if (n, d) == (7, "down") else c) for n, d, c in listed],
                             SIZE, printed=cell_numbers, linked=TIED)
as_printed = bg.from_counts([(n, d, 17 if (n, d) == (11, "across") else c) for n, d, c in listed], SIZE)
lost = bg.from_counts([light for light in listed if light[0] != 27], SIZE)
unread = bg.from_counts([(27, None, None) if n == 27 else (n, d, c) for n, d, c in full], SIZE,
                        printed=cell_numbers)
# Listener No 2979 (12x12), the same turned upside down. Its page prints 1
# down as (9); the light is 8 long.
G2979 = ("....b.+..b..", "....b....+r.", "rrrrb....b..", "...bbrrr.b.b", "rrrrb.b..bb.", "..b.++bb.b..",
         ".bb..+rb....", "b.b....++rr.", "..brrr.b....", "..b....+rrr.", "rrb..b.b....", "....r.......")
turned = rg.lights_from_grid(G2979)
counts_only = bg.from_counts(turned, 12, max_nodes=50_000)
pictured = bg.from_counts(turned, 12, seen=G2979)
misprint = bg.from_counts([(n, d, 9 if (n, d) == (1, "down") else c) for n, d, c in turned], 12, seen=G2979)
split = bg.from_counts(turned, 12, seen={k: 0 for k in sides(G2979)})
# An unsymmetric grid that meets every number and count, one bar of it not in
# the picture: as a symmetric grid with one count misread would come out.
one_off = bg.from_counts(listed, SIZE, printed=cell_numbers, linked=TIED,
                         seen=sides(G778, OPEN, flipped={(0, 9, "r")}))
# A page's ink: as thick as a bar 1, as thin as a rule -1, at the line 0.
ink = bg.picture({"thin": 4.0, "sides": {(0, 0, "r"): 12.0, "[0, 1, \"b\"]": 4.0, (1, 0, "r"): 6.0}})

check("the answers pin down one grid", len(found), 1)
check("its bars are the ones it was numbered from", "|".join(bars), "|".join(BARS))
check("every cell holds its letter", "|".join(rows), "|".join(LETTERS))
check("a grid with bars is barred, one with blocks is not",
      (rg.barred(BARS), rg.barred(("..#", "...", "#.."))), (True, False))
check("a wrong answer fits no grid", len(bg.solve(wrong, size=5)), 0)
check("a one-letter light is refused",
      bg.solve(entries + [{"number": 9, "direction": "across", "answer": "A"}], size=5), None)
check("a (cols, rows) grid round-trips, and its transpose fits nothing",
      (len(wfound), "|".join(bg.layout(wide, wfound[0], size=(6, 4))[1]) == "|".join(WBARS),
       len(bg.solve(wide, size=(4, 6)))), (1, True, 0))
check("a light's candidates: the crossings keep the one that fits",
      (len(fills), fills[0][1][(1, "across")] == entries[0]["answer"] if fills else None),
      (1, True))
check("candidates of different lengths are refused", bg.solve_words(mixed, size=5), None)
check("an unnumbered unclued light goes back where it was",
      (len(ufound), ufound[0][2] == [(word, y * 6 + x, alone[1])]), (1, True))



def told(got):
    """What from_counts said, without its count of the grids."""
    return got["status"], got["how"], got["turn"], got["rows"]


check("numbers, counts, linked totals and cell numbers settle an unsymmetric grid",
      told(by_cells), ("settled", "numbers", False, G778))
check("so does its picture, which shows the shut runs of two open",
      told(by_picture), ("settled", "picture", False, G778))
check("a linked clue's lights left free leave more than one grid",
      (untied["status"], untied["rows"], untied["remaining"] > 1), ("several", None, True))
check("numbers and counts alone do not settle it", (uncut["status"] == "settled", uncut["rows"]), (False, None))
check("a search cut off settles nothing and says so",
      (cut["status"], cut["rows"], cut["more"]), ("stopped", None, True))
check("a count the cell numbers contradict fits no grid", told(wrong_count), ("none", None, False, None))
check("a count longer than the grid is refused",
      (as_printed["status"], as_printed["why"]), ("unusable", "11 across has 17 letters and the grid room for 13"))
check("a number no clue has is refused", (lost["status"], lost["why"]), ("unusable", "no clue is numbered 27"))
check("a number whose clue is unread may start either way", told(unread), ("settled", "numbers", False, G778))
check("a symmetric grid's counts alone leave several",
      (counts_only["status"], counts_only["turn"], counts_only["rows"]), ("several", True, None))
check("its picture picks one", told(pictured), ("settled", "picture", True, G2979))
check("a misprinted count is never excused by the picture", (misprint["status"] == "settled", misprint["rows"]),
      (False, None))
check("an unsymmetric grid the picture speaks against is doubtful, not settled",
      (one_off["status"], one_off["rows"], one_off["nearest"]), ("doubtful", None, G778))
check("a picture that says nothing picks nothing", (split["status"], split["rows"]), ("several", None))
check("a picture's ink as evidence", {k: round(v, 2) for k, v in ink.items()},
      {(0, 0, "r"): 1.0, (0, 1, "b"): -1.0, (1, 0, "r"): 0.0})

# settle_sizes: the size unknown. No 778 lettered at random, so that no word helps but by its crossings.
SIZES = [(10, 10), (13, 11), (12, 12), (13, 13)]
draw = random.Random(1)
SQUARES = ["".join(draw.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in row) for row in G778]
answered = [(n, d, len(cells), "".join(SQUARES[y][x] for y, x in cells))
            for (n, d), cells in rg.light_cells(G778).items()]


def settled(lights, **bound):
    got = bg.settle_sizes(lights, SIZES, **bound)
    return got["status"], got["size"], got["bars"] and tuple(got["bars"])


def hiding(*keys, counts=()):
    """`answered` without the answers of `keys`, each count of `counts` ({light: count}) in place of its own."""
    counts = dict(counts)
    return [(n, d, counts.get((n, d), c), None if (n, d) in keys else w) for n, d, c, w in answered]


NOT = (None, None)
check("answers and counts settle the grid and its size", settled(answered), ("settled", (13, 11), G778))
check("so they do with a count the page does not give", settled(hiding(counts={(4, "down"): None})),
      ("settled", (13, 11), G778))
check("answers missing leave more than one grid", settled(hiding((4, "down"), (38, "down"), (13, "down"))),
      ("several", *NOT))
# 38 down's 3 read as a 2: one grid holds that very list, and it is not the puzzle's.
check("a wrong count one other grid meets settles nothing",
      settled(hiding((38, "down"), (4, "down"), counts={(38, "down"): 2})), ("several", *NOT))
check("a count its answer contradicts settles nothing: either may be the misread one",
      settled(hiding(counts={(38, "down"): 2})), ("several", *NOT))
check("a clue lost whole, its number kept by the down clue, settles nothing",
      settled([light for light in answered if light[:2] != (8, "across")]), ("several", *NOT))
check("a search cut off settles nothing", settled(answered, max_nodes=50), ("stopped", *NOT))
spent = bg.settle_sizes(answered, SIZES[:2])["nodes"]
check("nor one that found the grid and stopped at a later size", settled(answered, max_nodes=spent + 1), ("stopped", *NOT))
check("a size the grid is not of fits none", bg.settle_sizes(answered, [(12, 12)])["status"], "none")
check("a light with no number is no list", bg.settle_sizes([(None, "down", 4, None), *answered], SIZES)["status"], "unusable")
# between(): two blind readings of No 2979, each wrong at sides the other has
# right. What they agree on, the numbers and the counts leave its one grid.
def reread(*flips):
    shut = {side for side, vote in sides(G2979, flipped=flips).items() if vote == 1}
    return ["".join(".rb+"[((y, x, "r") in shut) + 2 * ((y, x, "b") in shut)] for x in range(12)) for y in range(12)]


one, other = reread((2, 3, "r"), (5, 5, "b")), reread((9, 5, "r"), (0, 6, "r"))
joined = bg.between(turned, 12, [one, other])
check("two readings wrong at different sides leave the one grid", (joined["status"], joined["rows"], joined["is_reading"]), ("settled", G2979, []))
check("and it says which reading was right", bg.between(turned, 12, [list(G2979), other])["is_reading"], [0])
alike = bg.between(turned, 12, [one, one])
check("two readings wrong alike print no such list", (alike["status"], alike["rows"]), ("none", None))
miscounted = [(n, d, c + 1 if (n, d) == (1, "down") else c) for n, d, c in turned]
check("a wrong count settles nothing", bg.between(miscounted, 12, [one, other])["status"] in ("none", "look"), True)
check("a reading of another size is no reading", bg.between(turned, 12, [one, other[:-1]])["status"], "unusable")
sys.exit(len(fails))
