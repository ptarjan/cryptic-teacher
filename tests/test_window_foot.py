"""WINDOW_FOOT: a ringed column over the grid ends at the grid's top, and no sub-column cut is measured from what stands under it
(telegraph-8038: the Quick crossword's numbers beside the grid cut every DOWN line over it)."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

GRID = (0, 500, 560, 1000)
RING = fa.BandLeft((0, None, 1005))
RING.edges, RING.top, RING.ink_edges = (0, 300, 700), 0, True

#: The DOWN column over the grid, its lines past the x the Quick's numbers stand at, and the Quick beside the grid under it.
DOWN = [(320, 100 + 40 * n, 690, 118 + 40 * n, f"{n + 1} Compensation for the ruin of one's") for n in range(6)]
QUICK = [(600, 620 + 20 * n, 680, 638 + 20 * n, f"{n + 1} Girl's name") for n in range(6)]
#: The word-level reading: one box a word, so no line of it runs across the cut.
WORDS = [w for x0, y0, _, y1, text in DOWN for w in ((x0, y0, x0 + 15, y1, text.split()[0]), (x0 + 25, y0, x0 + 200, y1, "Compensation"),
                                                     (x0 + 290, y0, 690, y1, "ruin"))]
WORDS += [w for x0, y0, x1, y1, text in QUICK for w in ((x0, y0, x0 + 12, y1, text.split()[0]), (x0 + 20, y0, x1, y1, "name"))]


def test_feet():
    wins = fa.windows(GRID, None, 15, None, RING)
    assert fa.window_feet(wins, GRID, None, RING) == [497, 497], "both columns stand over the grid"
    beside = [(560, 900, 900, 0)]
    assert fa.window_feet(beside, GRID, None, RING) == [1005], "a column right of the grid runs on down"


def test_no_cut_from_under_the_foot():
    rows = [[w] for w in DOWN + QUICK]
    words = [[w] for w in WORDS]
    fa.set_sub_cuts([rows, words], GRID, None, 15, None, RING, None, None, None, None, rapid={"ch": rows, "times": words})
    try:
        assert all(c < 320 for c in fa.SUB_CUTS.get()), fa.SUB_CUTS.get()
        down = fa.columns(rows, GRID, None, 15, None, RING)[1]
        assert [ln[4] for ln in down] == [w[4] for w in DOWN]
    finally:
        fa.SUB_CUTS.set(())
        fa.SUB_GAPS.set(())
        fa.SUB_DROPPED.set(())


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
