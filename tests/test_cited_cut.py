"""CITED_CUT: block_cut says a clue_block_heading box stands on its band's top edge (the clue block runs on over the band); cut_band_lines joins the
band over it and stops at the first gap or the page top, so the heading stands over the block's first line; cited_cut_stale is due for a loose-title
row that is not whole, never for a whole one, one already stamped, or one titled another way. Hand-built words, no reads."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import file_archive_org_puzzles as fa

H = 22


def clue_lines(y0, first, n, x=100):
    """n clue lines from y0, 40 px apart, numbered from `first`, each ending in a count."""
    out = []
    for i in range(n):
        y = y0 + 40 * i
        out.append((x, y, x + 20, y + H, str(first + i)))
        out.append((x + 30, y, x + 330, y + H, "Some clue words here (6)"))
    return out


# A block of ten clues from y 1000; the band starts at y 1030, so the first line it holds (clue 2's, y 1040) is on its top edge: cut.
words = clue_lines(1000, 1, 10)
band_cut = (0, 1030, 600, 1500)
cut_words = [w for w in words if w[1] >= 1030]
assert fa.block_cut(cut_words, band_cut)
assert not fa.block_cut(words, (0, 800, 600, 1500))  # the same print with room over it: no cut
assert not fa.block_cut([], band_cut) and not fa.block_cut(cut_words[:1], band_cut)

# cut_band_lines: the band over holds news text, a gap, then clue 1; the heading box stands over clue 1, not clue 2.
news = [(100, 700 + 40 * i, 420, 700 + 40 * i + H, "news words in a column of the page") for i in range(5)]
asked = []
page = {band_cut: cut_words, (0, 560, 600, 1030): news + [w for w in words if w[1] < 1030]}


def read(box):
    asked.append(tuple(box))
    return page.get(tuple(box), [])


lines = fa.cut_band_lines(read, band_cut)
box = fa.clue_block_heading(lines, fa.quick_rows(lines))
assert asked == [band_cut, (0, 560, 600, 1030)], asked  # one band over, then the gap over the first line stops it
assert box is not None and box[3] + 5 == 1000, box  # just over clue 1's line

# A band whose height reaches over the page top is clamped to y 0 (the last band).
band2 = (0, 300, 600, 770)
page = {band2: clue_lines(310, 1, 10), (0, 0, 600, 300): news}
asked.clear()
fa.cut_band_lines(read, band2)
assert asked == [band2, (0, 0, 600, 300)], asked
# A band nothing was read over stops the loop.
asked.clear()
page = {band2: clue_lines(310, 1, 10)}
fa.cut_band_lines(read, band2)
assert asked == [band2, (0, 0, 600, 300)], asked
# A band that does not touch the clue block's top is read alone.
asked.clear()
page = {(0, 800, 600, 1500): words}
fa.cut_band_lines(read, (0, 800, 600, 1500))
assert asked == [(0, 800, 600, 1500)], asked

rel = "GaleTelegraph1957UKEnglish/1957-01-01"
key = next(iter(fa.current_keys(fa.paper_of(rel))))
row = {"edition": rel, "scanKey": key, "scan": {fa.CITED_READ: True, "puzzles": [{"number": 9680, "citedBox": fa.CITED_LOOSE_BOX}]},
       "verdicts": [{"number": 9680, "complete": False, "blank": {"1-down": "x"}}]}
assert fa.cited_cut_stale(row)
assert not fa.cited_cut_stale({**row, "verdicts": [{"number": 9680, "complete": True}]})  # a whole page is never due
assert not fa.cited_cut_stale({**row, "scan": {**row["scan"], fa.CITED_CUT: True}})
assert not fa.cited_cut_stale({**row, "scan": {**row["scan"], "puzzles": [{"number": 9680, "citedBox": "the across heading its cited number's figures agree with"}]}})
assert not fa.cited_cut_stale({**row, "scanKey": "0000"}) and not fa.cited_cut_stale({})
print("ok")
