"""LEFT_OVER: the clue columns over a grid and left of it, on word boxes read off the 1943-05-16 Sunday Times (No 959)."""
import _path
from PIL import Image, ImageDraw

import file_archive_org_puzzles as fa

GRID = (2460, 3975, 3175, 4650)
TITLE = (2480, 3702, 3477, 3745)
PAGE = (3869, 4932)
#: Five columns of real lines (x0, y0, x1, y1, text): two left of the grid, three over it, and the second column's narrow
#: strip beside the solution of the week before.
COLUMNS = [
    [(2014, 3753, 2116, 3775, "ACROSS"), (1963, 3780, 2177, 3803, "1 She waltzed her"), (1985, 3799, 2175, 3824, "way to fame. (3,"),
     (1951, 3843, 2044, 3867, "10 Song"), (1951, 3886, 2036, 3908, "11 By"), (1985, 3920, 2177, 3946, "Fortune hath"),
     (1969, 4017, 2175, 4043, "12 We are all sub-"), (1952, 4066, 2175, 4088, "13 Not the sort of")],
    [(2216, 3750, 2440, 3771, "19 The lowing of"), (2251, 3769, 2410, 3792, "the herd? (8)"), (2216, 3795, 2440, 3819, "20 Give me hens for"),
     (2215, 3842, 2439, 3867, "22 Elgar's circum-"), (2249, 3862, 2439, 3884, "stancial accom-"), (2214, 3908, 2436, 3930, "24 Mechanically"),
     (2286, 4179, 2367, 4201, "DOWN"), (2221, 4207, 2438, 4230, "2 Colour and sound"),
     (2310, 4272, 2439, 4298, "3 Abate-"), (2313, 4492, 2441, 4515, "6 No, it's")],
    [(2470, 3748, 2694, 3774, "8 In which the"), (2498, 3776, 2703, 3798, "strolling player is"), (2481, 3798, 2667, 3821, "cast? (7,2,4)"),
     (2474, 3827, 2690, 3851, "9 These are the"), (2487, 3851, 2689, 3876, "ones on which it"), (2462, 3923, 2688, 3946, "14 His work in-")],
    [(2751, 3748, 2942, 3773, "chip off the old"), (2752, 3770, 2897, 3793, "block. (5, 5)"), (2717, 3795, 2939, 3817, "17 Describes the"),
     (2747, 3817, 2940, 3840, "factory manager"), (2747, 3852, 2939, 3879, "does in excess of"), (2715, 3900, 2936, 3923, "18 I crave no flower.")],
    [(2994, 3742, 3193, 3776, "air? Something"), (2998, 3765, 3188, 3790, "catching per-"), (2963, 3808, 3187, 3831, "23 Such clothes in"),
     (2993, 3830, 3187, 3849, "a service would"), (2995, 3846, 3188, 3871, "conflict with the"), (2961, 3917, 3189, 3947, "25 Bede's brother.")],
]


def printed(columns):
    """A white page with a black box where each word stands, so the gutters are measured off its ink."""
    img = Image.new("L", PAGE, 255)
    draw = ImageDraw.Draw(img)
    for column in columns:
        for x0, y0, x1, y1, _ in column:
            draw.rectangle((x0, y0, x1, y1), fill=0)
    return img


def read_as(monkeypatch, columns):
    words = [w for column in columns for w in column]
    monkeypatch.setattr(fa, "rapid_lines", lambda *args, **kwargs: [[w] for w in words])
    monkeypatch.setattr(fa, "shaped_on", lambda img, box: box == GRID)
    monkeypatch.setattr(fa, "grids_on", lambda img, shaped=None: [GRID])
    return printed(columns)


def test_every_column_is_read_in_order(monkeypatch):
    img = read_as(monkeypatch, COLUMNS)
    grid, block = fa.left_over_columns(img, GRID, TITLE, "1943-05-16_959", fa.GALE_SUNDAY_TIMES)
    assert grid == GRID
    windows = fa.windows_of(grid, left=block)
    assert len(windows) == 5
    for column, (x0, x1, right, top) in zip(COLUMNS, windows):
        for w in column:
            assert x0 <= w[0] < x1 and w[2] <= right and w[1] >= top, (w, x0, right, top)


def test_a_title_box_of_its_first_word_finds_the_grid(monkeypatch):
    img = read_as(monkeypatch, COLUMNS)
    got = fa.left_over_columns(img, (2040, 3760, 2080, 3790), (2100, 3702, 2220, 3745), "1943-05-16_959", fa.GALE_SUNDAY_TIMES)
    assert got is not None and got[0] == GRID


def test_lists_that_all_stand_over_the_grid_are_not_this_layout(monkeypatch):
    img = read_as(monkeypatch, COLUMNS[2:])
    assert fa.left_over_columns(img, GRID, TITLE, "1943-05-16_959", fa.GALE_SUNDAY_TIMES) is None


def test_a_region_that_is_no_grid_is_refused_and_nothing_is_read(monkeypatch):
    img = printed(COLUMNS)  # words and no grid: the real grid search finds none
    ImageDraw.Draw(img).rectangle((2460, 3975, 3175, 3985), fill=0)  # a rule under the title
    monkeypatch.setattr(fa, "rapid_lines", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("read")))
    for box in ((2460, 3975, 3175, 3985), (2014, 3753, 2440, 4200), None):
        assert fa.left_over_columns(img, box, TITLE, "1943-05-16_959", fa.GALE_SUNDAY_TIMES) is None, box


def test_a_column_of_numbers_inside_a_span_splits_it():
    assert fa.split_spans([(1103, 1494), (1513, 2295)], [1512, 1894], 180) == [(1103, 1494), (1513, 1894 - fa.RING_FOOT), (1894, 2295)]
    assert fa.split_spans([(1103, 1494), (1513, 1889)], [1105, 1512, 1600], 180) == [(1103, 1494), (1513, 1889)]


def test_an_across_heading_with_one_letter_misread():
    assert fa.across_one_off("AOROSS") and fa.across_one_off("ACROSS.")
    assert not any(fa.across_one_off(t) for t in ("acres;", "ACRES", "Across", "AOBOSS", "CROSSWORD"))


def test_no_sub_column_cut_in_the_windows_of_measured_columns(monkeypatch):
    img = read_as(monkeypatch, COLUMNS)
    grid, block = fa.left_over_columns(img, GRID, TITLE, "1943-05-16_959", fa.GALE_SUNDAY_TIMES)
    words = [[w] for column in COLUMNS for w in column]
    fa.SUB_CUTS.set(())
    fa.set_sub_cuts([words], grid, None, 40, None, block, None, None, None, None)
    assert fa.SUB_CUTS.get() == ()


def test_only_a_refused_read_of_a_paper_not_clues_above_is_offered_the_window():
    refused = {"refused": "no reading parses", "cause": "no-reading-parses"}
    assert fa.left_over_refused(refused, None, [], None, fa.GALE_SUNDAY_TIMES)
    assert not fa.left_over_refused(refused, None, [], None, fa.GALE_TELEGRAPH)
    assert not fa.left_over_refused(refused, None, [(fa.LEFT_OVER, None)], None, fa.GALE_SUNDAY_TIMES)
    assert not fa.left_over_refused({}, {"entries": []}, [], None, fa.GALE_SUNDAY_TIMES)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
