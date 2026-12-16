"""measured_columns, clipped_top_strips, lifted_words (a column whose first line the clue box's top edge cuts: Independent 1999-03-12
No 3868's third column, "no way out" under the edge, "book of useful hints" and "Accused left in a pickle" above it) and split_across's
straddling number (two columns' first lines under the grid read as one box: Times 1961-11-22 No 9843 "4 Done by turnspits ? 22 i.e. ...",
1963-04-26 No 10283 "6 Riot rule might in-\"'22 Joseph"). A plain script; the words are the cached RapidOCR readings."""
import json
import os
import sys
import tempfile

os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, "tools")
import file_archive_org_puzzles as fa

BOX = (166, 4165, 1441, 5301)
# Words of the window read in BOX: three columns of lines (the third's first, "no way out", starts 1 px under the edge).
INSIDE = [(323, 4185, 446, 4215, "ACROSS"), (248, 4216, 495, 4244, "Fly home by way of"), (248, 4243, 494, 4272, "Luxembourg in the"),
          (248, 4271, 540, 4300, "dark? Absolutely! (3-5)"), (248, 4298, 493, 4326, "No time for articles"),
          (616, 4189, 930, 4220, "to lose heart, maybe? (6)"), (571, 4216, 924, 4250, "23 Stolen biscuits originally"),
          (616, 4248, 844, 4274, "seen in picture (8)"), (610, 4274, 881, 4306, "Hard to get into dirty"),
          (984, 4166, 1205, 4192, "no way out (3-2-3)"), (984, 4191, 1214, 4218, "Lots of whitewash"),
          (983, 4217, 1284, 4249, "deliveries in small open"), (983, 4247, 1141, 4274, "vessels (5-3)")]
# The same page read in a window that began higher.
ABOVE = [(985, 4108, 1285, 4135, "book of useful hints (10)"), (986, 4138, 1289, 4161, "Accused left in a pickle"),
         (982, 4164, 1206, 4192, "no way out (3-2-3)"), (984, 4192, 1214, 4217, "Lots of whitewash")]

cols = fa.measured_columns(INSIDE)
assert len(cols) == 3, cols

strips = fa.clipped_top_strips(INSIDE, BOX)
# Only the third column is cut: the first opens on a heading, the second 24 px under the edge (a step is ~28).
assert len(strips) == 1 and strips[0][0] <= 984 and strips[0][2] >= 1284, strips
assert strips[0][1] < BOX[1] < strips[0][3], strips

lifted = fa.lifted_words(INSIDE, ABOVE, BOX)
texts = [w[4] for w in lifted]
assert "book of useful hints (10)" in texts and "Accused left in a pickle" in texts, texts
assert texts.count("no way out (3-2-3)") == 1 and texts.count("Lots of whitewash") == 1, texts
assert len(lifted) == len(INSIDE) + 2, texts

# A line above that is not the column's own (a gap of two lines, another column's x) is not taken.
FAR = [(985, 4000, 1285, 4027, "far above"), (300, 4130, 400, 4160, "other column")]
assert fa.lifted_words(INSIDE, FAR, BOX) == INSIDE

# A column that opens on a clue number is whole.
OWN = [(10, 100, 200, 126, "7 Lots of whitewash"), (10, 128, 200, 154, "deliveries in small"), (10, 156, 200, 182, "vessels (5-3)")]
assert fa.clipped_top_strips(OWN, (0, 98, 300, 300)) == []

# split_across: the gutter at x = 810 (9843) and 775 (10283).
a = (564, 4770, 1291, 4815, "4 Done by turnspits ? 22 i.e., three ells, with one ell finally")
got = fa.split_across([a], [810], 29)
assert [w[4] for w in got] == ["4 Done by turnspits ?", "22 i.e., three ells, with one ell finally"], got
b = (498, 4674, 1215, 4707, "6 Riot rule might in-\"'22 Joseph,  the bottleand make it")
got = fa.split_across([b], [775], 29)
assert len(got) == 2 and got[1][4].startswith("22 Joseph") and got[0][4] == "6 Riot rule might in-", got
# A row with no second number at the gutter stays whole (a notice across both columns).
c = (498, 4674, 1215, 4707, "5 Moussorgsky's agile little fellow had a nip at X, as the notice says in full")
assert fa.split_across([c], [775], 29) == [c]
# The short strip first (lift_strips, lift_found, top_lifted). One column, x 100-400, 40 lines 28 px apart and 24 high, the first
# 1 px under the edge (2000) so the window's top cuts it; its lead lines stand above it as far as `ALL` has them. The line step is
# 28 (the median top step; the median height 24 is less), the strip's foot 2028.
EDGE = 2000
CBOX = (0, EDGE, 0, 0)
PAGE = [(100, EDGE + 1 + 28 * i, 400, EDGE + 25 + 28 * i, "line %d of the clue" % i) for i in range(40)]
UNIT = 28
cut = fa.clipped_top_strips(PAGE, CBOX)
assert len(cut) == 1 and cut[0][3] == EDGE + UNIT and cut[0][1] == EDGE - (PAGE[-1][3] - PAGE[0][1]), cut
FULL = cut[0]  # the whole strip: 884 to 2028
assert fa.lift_unit(PAGE, FULL, CBOX) == UNIT
# A column read as words stacked 3 px apart (a step of 3) takes its word height as the unit.
FLAT = [(100, EDGE + 1 + 3 * i, 400, EDGE + 25 + 3 * i, "w%d" % i) for i in range(6)]
assert fa.lift_unit(FLAT, (100, 1900, 400, EDGE + 3), CBOX) == 24


def above(n, heading=True, more=0):
    """Lead lines 1..n over the column's first line (4 px of gap between lines), then a heading, then `more` lines of other print."""
    out = [(100, EDGE + 1 - 28 * j, 400, EDGE + 25 - 28 * j, "lead %d of the clue" % j) for j in range(1, n + 1)]
    if heading:
        j = n + 1
        out.append((100, EDGE + 1 - 28 * j, 400, EDGE + 25 - 28 * j, "ACROSS"))
        out += [(100, EDGE + 1 - 28 * (j + k), 400, EDGE + 25 - 28 * (j + k), "other %d print" % k) for k in range(1, more + 1)]
    return out


def reader_of(print_above, asked):
    """A reader of strips that records them: the words of `print_above` whole inside the strip."""
    def read(strip):
        asked.append(tuple(strip))
        return [w for w in print_above if w[1] >= strip[1] and w[3] <= strip[3] and strip[0] <= w[0] and w[2] <= strip[2]]
    return read


# The strips to try: LIFT_STEPS steps over the edge, then twice as many, the last the whole strip.
tries = fa.lift_strips(FULL, CBOX, UNIT)
assert tries[0] == (100, EDGE - fa.LIFT_STEPS * UNIT, 400, EDGE + UNIT) and tries[-1] == tuple(FULL), tries
assert [EDGE - t[1] for t in tries[:-1]] == [fa.LIFT_STEPS * UNIT * 2 ** k for k in range(len(tries) - 1)], tries
assert all(t[3] == EDGE + UNIT and t[0] == 100 and t[2] == 400 for t in tries) and len(tries) == 4, tries
# A column shorter than the first strip is read whole at once.
assert fa.lift_strips((100, EDGE - 100, 400, EDGE + UNIT), CBOX, UNIT) == [(100, EDGE - 100, 400, EDGE + UNIT)]

# What is read for each: the first strip whole, then each taller one's new part alone, down to LIFT_REACH steps under the last top.
parts = tries[:1] + [(t[0], t[1], t[2], low[1] + fa.LIFT_REACH * UNIT) for low, t in zip(tries, tries[1:])]

# 3 lead lines and the heading (more print above it): the chain tops out 84 px over the edge, 3 steps clear of the strip's top
# (1776) many times over, and the heading is whole in the strip: one short read.
page = above(3, True, 20)
asked = []
found = fa.lift_found(reader_of(page, asked), FULL, PAGE, CBOX)
assert asked == [tries[0]], asked
assert fa.lifted_words(PAGE, found, CBOX) == fa.lifted_words(PAGE, [w for w in page if w[1] >= FULL[1]], CBOX)
assert len(fa.lifted_words(PAGE, found, CBOX)) == len(PAGE) + 3
# Nothing above the edge: the chain is the column's first line, 225 px under the strip's top.
asked = []
assert fa.lift_found(reader_of([], asked), FULL, PAGE, CBOX) == [] and asked == [tries[0]], asked
# 12 lead lines then the heading: the first strip holds 8 of them (the chain's top, 1777, is at the strip's top): read again at twice
# the height, where the heading stands 3+ steps under the top.
page = above(12, True, 20)
asked = []
found = fa.lift_found(reader_of(page, asked), FULL, PAGE, CBOX)
assert asked == parts[:2], asked
assert fa.lifted_words(PAGE, found, CBOX) == fa.lifted_words(PAGE, [w for w in page if w[1] >= FULL[1]], CBOX)
assert len(fa.lifted_words(PAGE, found, CBOX)) == len(PAGE) + 12
# A chain that never breaks (print all the way up) is read at each height up to the whole strip's, and gives what the whole strip does.
page = above(60, False)
asked = []
found = fa.lift_found(reader_of(page, asked), FULL, PAGE, CBOX)
assert asked == parts, asked
whole = [w for w in page if w[1] >= FULL[1]]
assert fa.lifted_words(PAGE, found, CBOX) == fa.lifted_words(PAGE, whole, CBOX) and len(whole) == 39
# The short strips agree with the whole one for every length of lead and every height of the first strip.
for n in range(0, 41):
    for steps in (3, 5, 8):
        for reach in (3, 4):
            was = (fa.LIFT_STEPS, fa.LIFT_REACH)
            fa.LIFT_STEPS, fa.LIFT_REACH = steps, reach
            try:
                page = above(n, n % 2 == 0, 5)
                found = fa.lift_found(reader_of(page, []), FULL, PAGE, CBOX)
            finally:
                fa.LIFT_STEPS, fa.LIFT_REACH = was
            assert fa.lifted_words(PAGE, found, CBOX) == fa.lifted_words(PAGE, [w for w in page if w[1] >= FULL[1]], CBOX), (n, steps, reach)

# A line the shorter strip's top cuts is taken from the part above it, whole; one lower in the overlap from the shorter strip; none twice.
low, tall = (100, 1776, 400, 2028), (100, 1552, 400, 2028)
got = fa.lift_joined(lambda s: [(100, 1764, 400, 1788, "whole"), (100, 1792, 400, 1816, "above"), (100, 1820, 400, 1844, "under")],
                     low, [(100, 1777, 400, 1788, "cut"), (100, 1792, 400, 1816, "above, short"), (100, 1820, 400, 1844, "under, short")], tall, 28)
assert [w[4] for w in got] == ["whole", "above", "under, short"], got

# top_lifted reads the short strip, keeps it under its own name, and uses a held whole strip as it stands.
import pathlib


class Img:
    def crop(self, box):
        return tuple(box)


def make_reader(print_above, asked):
    def read_words(crop, which):
        asked.append(crop)
        return [(w[0] - crop[0], w[1] - crop[1], w[2] - crop[0], w[3] - crop[1], w[4]) for w in print_above
                if crop[0] <= w[0] and w[2] <= crop[2] and crop[1] <= w[1] and w[3] <= crop[3]]
    return read_words


NAME = lambda st: ",".join(str(int(v)) for v in st)
wins = [(100, 400, 0, EDGE)]
lines = [[w] for w in PAGE]
page = above(3, True, 20)
fa.CROPS = pathlib.Path(tempfile.mkdtemp())
lift_path = fa.CROPS / "rapid" / ("p-1.%s.lift.json" % fa.reader_key("ch"))
asked = []
fa.read_words = make_reader(page, asked)
got = fa.top_lifted(Img(), lines, wins, "p-1", "ch")
assert asked == [tries[0]], asked
assert [w[0][4] for w in got[:3]] == ["lead %d of the clue" % j for j in (1, 2, 3)], got[:3]
assert got[3:] == lines and len(got) == len(lines) + 3, got[:4]
held = json.loads(lift_path.read_text())
assert list(held) == [NAME(tries[0])], list(held)
# Read again: the short strip is held, nothing is read.
assert fa.top_lifted(Img(), lines, wins, "p-1", "ch") == got and asked == [tries[0]]
# A file that holds the whole strip's entry is used as it is (pages already read replay), the reader not asked.
lift_path.write_text(json.dumps({NAME(FULL): [w for w in above(5, True, 0) if w[1] >= FULL[1]]}))
asked.clear()
again = fa.top_lifted(Img(), lines, wins, "p-1", "ch")
assert asked == [] and len(again) == len(lines) + 5, (asked, len(again))
# No lead line above: the lines as read.
fa.CROPS = pathlib.Path(tempfile.mkdtemp())
fa.read_words = make_reader([], [])
assert fa.top_lifted(Img(), lines, wins, "p-2", "ch") == lines

print("ok")
