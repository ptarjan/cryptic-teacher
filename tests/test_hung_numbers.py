"""HUNG_NUMBERS, QUARTER_MISREAD (fa.hung_edge, fa.quarter_rising, fa.text_columns): four clue columns under a grid whose
numbers hang left of it. Ink shares and lines built here: no OCR, no page."""

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
from PIL import Image, ImageDraw

GX0 = 2000


def ink(*runs):
    """{x: share} inked over each (from, to) left and right of the grid's edge."""
    return {GX0 + x: 0.3 for a, b in runs for x in range(a, b)}


def test_the_edge_lands_between_the_rule_and_the_numbers():
    print_ = ink((-39, -36), (-24, -11), (-1, 60))  # the column rule, the numbers, the text
    edge = fa.hung_edge(print_, GX0, GX0 - 15, 1.0)
    assert GX0 - 36 <= edge < GX0 - 24
    assert print_.get(edge, 0) == 0


def test_a_margin_that_already_holds_the_numbers_stays():
    print_ = ink((-39, -36), (-24, -11), (-1, 60))
    assert fa.hung_edge(print_, GX0, GX0 - 40, 1.0) == GX0 - 40
    indented = ink((-6, 7), (19, 80))  # text far enough right of the grid: its numbers lie inside the margin
    assert fa.hung_edge(indented, GX0, GX0 - 15, 1.0) == GX0 - 15


def test_nothing_hung_or_no_white_leaves_the_edge():
    assert fa.hung_edge(ink((-1, 60)), GX0, GX0 - 15, 1.0) == GX0 - 15
    assert fa.hung_edge(ink((-70, -11), (-1, 60)), GX0, GX0 - 15, 1.0) == GX0 - 15


def hung(test):
    """`test` run as hung_fill reads (HUNG_QUARTERS)."""
    def run():
        token = fa.HUNG_QUARTERS.set(True)
        try:
            test()
        finally:
            fa.HUNG_QUARTERS.reset(token)
    run.__name__ = test.__name__
    return run


def test_the_loop_s_windows_read_as_before():
    assert fa.quarter_rising([1, 6, 9, 10, 4, 22]) is None
    prose = [(i * 10, i * 10 + 8, 0, 100, f"the prize winners were {i}") for i in range(14)]
    clue = [(i * 10, i * 10 + 8, 0, 100, f"{i + 1} Bird") for i in range(14)]
    assert len(fa.text_columns([clue, clue, prose, clue])) == 3


def test_blank_lights_are_filled_and_no_clue_changed():
    def entry(n, text):
        return {"number": n, "direction": "down", "length": 5, "clue": {"text": text}}
    mine = {"grid": "g", "entries": [entry(1, "A wife's estate"), entry(2, ""), entry(3, ""), entry(4, "")]}
    theirs = {"grid": "g", "entries": [entry(1, "Other words"), entry(2, "Distress"), entry(3, "A wife's estate"), entry(4, "Sham")]}
    verdict = {"agreed": 1, "blank": {"2-down": "x", "3-down": "x", "4-down": "x"}}
    got, out = fa.fill_blanks(verdict, mine, {"blank": {"4-down": "not a word"}}, theirs)
    assert [e["clue"]["text"] for e in out["entries"]] == ["A wife's estate", "Distress", "", ""]
    assert got["hungFilled"] == ["2-down"] and got["agreed"] == 2 and sorted(got["blank"]) == ["3-down", "4-down"]
    assert fa.fill_blanks(verdict, mine, {}, dict(theirs, grid="h")) == (verdict, mine)


@hung
def test_one_misread_number_is_passed_over():
    assert fa.quarter_rising([1, 6, 9, 10, 4, 22]) == [1, 6, 9, 10, 22]
    assert fa.quarter_rising([1, 6, 9]) == [1, 6, 9]
    assert fa.quarter_rising([6, 1, 9, 3, 22]) is None
    assert fa.quarter_rising([5, 3]) is None
    assert fa.quarter_bands_rise([1, 6, 9, 10, 13, 4, 22], [1, 2, 3], [24, 25], [14, 16])
    assert not fa.quarter_bands_rise([1, 6, 2, 10, 3, 4, 22], [1, 2, 3], [24, 25], [14, 16])


@hung
def test_no_column_of_the_four_is_prose():
    def column(text, n=14):
        return [(i * 10, i * 10 + 8, 0, 100, f"{text} {i}") for i in range(n)]
    clue = [(i * 10, i * 10 + 8, 0, 100, f"{i + 1} Bird") for i in range(14)]
    got = fa.text_columns([clue, clue, column("the prize winners were"), clue])
    assert len(got) == 4 and all(got)


def page(rule=None, numbers=False, wide=3, dashed=False):
    """A page's strip under a grid at GX0: clue text from its edge, a column rule `rule` px left of the text
    and numbers hung at 26 to 14 px left of it."""
    img = Image.new("L", (3296, 700), 255)
    pen = ImageDraw.Draw(img)
    text = GX0 - 1
    for y in range(50, 370, 21):
        for x in range(text, GX0 + 180, 9):
            pen.rectangle((x, y, x + 6, y + 13), fill=0)
        if numbers and y % 2 == 0:  # two digits, a thin "1" set apart from the next
            pen.rectangle((GX0 - 26, y, GX0 - 23, y + 11), fill=0)
            pen.rectangle((GX0 - 18, y, GX0 - 12, y + 11), fill=0)
    if rule:
        for y in range(0, 700, 15 if dashed else 700):
            pen.rectangle((text - rule - wide + 1, y, text - rule, y + 11 if dashed else 699), fill=0)
    return img


GRID = (GX0, -500, GX0 + 720, 40)


def test_a_thin_rule_alone_never_widens():
    for rule in range(9, 29):
        for wide in (1, 3, 6):
            assert fa.hung_margin(page(rule, wide=wide), GRID, 15) == 15, (rule, wide)
        assert fa.hung_margin(page(rule, dashed=True), GRID, 15) == 15, rule


def test_hung_numbers_widen_with_or_without_a_rule():
    assert fa.hung_margin(page(numbers=True), GRID, 15) > 26
    assert 26 < fa.hung_margin(page(rule=44, numbers=True), GRID, 15) < 44 - 6


@hung
def test_a_down_heading_over_the_third_column_cuts_the_fourth_too():
    def line(y, text, x):
        return (y, y + 18, x, x + 190, text)
    cols = [[line(0, "ACROSS", 0), line(20, "1 a", 0), line(40, "5 b", 0)], [line(20, "25 c", 200), line(40, "28 d", 200)],
            [line(20, "29 e", 400), line(40, "32 f", 400), line(120, "DOWN", 400), line(140, "1 g", 400), line(160, "13 h", 400)],
            [line(20, "33 i", 600), line(40, "34 j", 600), line(140, "17 k", 600), line(160, "18 l", 600)]]
    got = [fa.quarter_lead(ln) for c in fa.quarter_reading_order(cols) for ln in c if fa.quarter_lead(ln) is not None]
    assert got == [1, 5, 25, 28, 29, 32, 33, 34, 1, 13, 17, 18]
    ordinary = [cols[0], cols[1], cols[2], [line(20, "14 i", 600), line(40, "15 j", 600), line(140, "17 k", 600)]]
    assert fa.quarter_reading_order(ordinary) is ordinary


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
