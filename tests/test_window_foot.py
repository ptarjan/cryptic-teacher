"""SUB_FOOT: where a sub-column cut measured only from the print beside the grid runs across the clue lines over the grid, a word
past it stays on its line (telegraph-8038: the Quick crossword's numbers beside the grid cut every DOWN line over it)."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

GRID = (0, 500, 560, 1000)
RING = fa.BandLeft((0, None, 1005))
RING.edges, RING.top, RING.ink_edges = (0, 300, 700), 0, True

#: The DOWN column over the grid, its lines past the x the Quick's numbers stand at, and the Quick beside the grid under it.
DOWN = [(320, 100 + 40 * n, 690, 118 + 40 * n, f"{n + 1} Compensation for the ruin of one's") for n in range(6)]
QUICK = [(600, 620 + 20 * n, 680, 638 + 20 * n, f"{n + 1} Girl's name") for n in range(6)]
#: The word-level reading: one box a word, so no line of it runs across the cut.
WORDS = [w for x0, y0, _, y1, text in DOWN for w in ((x0, y0, x0 + 15, y1, text.split()[0]), (x0 + 25, y0, x0 + 270, y1, "Compensation"),
                                                     (x0 + 280, y0, 690, y1, "ruin"))]
WORDS += [w for x0, y0, x1, y1, text in QUICK for w in ((x0, y0, x0 + 12, y1, text.split()[0]), (x0 + 20, y0, x1, y1, "name"))]


def test_feet():
    wins = fa.windows(GRID, None, 15, None, RING)
    assert fa.window_feet(wins, GRID, None, RING) == [1005, 1005], "columns() lays the window's words to its foot"
    assert fa.window_feet(wins, GRID, None, RING, clues=True) == [497, 497], "both columns' clue lists stand over the grid"
    beside = [(560, 900, 900, 0)]
    assert fa.window_feet(beside, GRID, None, RING, clues=True) == [1005], "a column right of the grid runs on down"


def test_a_word_past_the_cut_stays_on_its_line():
    rows = [[w] for w in DOWN + QUICK]
    words = [[w] for w in WORDS]
    fa.set_sub_cuts([rows, words], GRID, None, 15, None, RING, None, None, None, None, rapid={"ch": rows, "times": words})
    try:
        down = [ln[4] for ln in fa.columns(words, GRID, None, 15, None, RING)[1]]
        assert down[:len(DOWN)] == [f"{n + 1} Compensation ruin" for n in range(len(DOWN))], down
        assert any("name" in ln for ln in down[len(DOWN):]) or len(down) == len(DOWN), "the print beside the grid stays its own"
    finally:
        fa.SUB_CUTS.set(())
        fa.SUB_SLICED.set(())
        fa.SUB_GAPS.set(())
        fa.SUB_DROPPED.set(())


def test_a_run_on_that_loses_a_line_is_not_taken():
    assert fa.keeps_lines("DOWN\n1 Compensation for the\nwardrobe?", "DOWN\n1 Compensation for the wardrobe?")
    assert not fa.keeps_lines("DOWN\n1 Fish takes", "DOWN but he won't\n1 Fish takes"), "the heading is run into"
    assert not fa.keeps_lines("ACROSS\n1 Can hens\nDOWN", "DOWN"), "a column left out"
    assert not fa.keeps_lines("DOWN\n1 Fish takes", "DOWN\n1 Fish takes\n13Flower"), "the list beside brought in"


def test_a_count_run_on_is_taken_only_where_the_next_clue_follows():
    without = [[(0, 0, 9, 9, "4 which might become alive"), (10, 9, 19, 9, "concerning"), (20, 0, 29, 9, "muddle has been going"),
                (30, 0, 39, 9, "5 The French")]]
    laid = [[(0, 0, 9, 9, "4 which might become alive on (1)"), (10, 9, 19, 9, "concerning"), (20, 0, 29, 9, "muddle has been going on (7)"),
             (30, 0, 39, 9, "5 The French")]]
    assert [line[4] for line in fa.run_on_only(without, laid)[0]] == [
        "4 which might become alive", "concerning", "muddle has been going on (7)", "5 The French"]


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
