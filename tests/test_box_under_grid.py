"""A box printed alone under the grid, which our reader takes for a last row, does not hold a page typed without it
(Listener 3930): file_typed_pages.without_strip."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


ROWS = [".r..", "..r.", "...."]
NUMBERS = [[0, 0, 1], [1, 0, 4]]


def cut(*last):
    return [grid for grid, _ in typed.without_strip([*ROWS[:2], *last], NUMBERS)]


def test_box_row_is_cut():
    assert ROWS in cut("bbbb", "....")
    assert ROWS in cut("bb.b", "..#.")  # the box's square dark, the bar above it unread
    assert ROWS in cut("..bb", "##..")  # a word printed in the box's first squares (Listener 3767)


def test_a_row_of_the_grid_stays():
    assert ROWS not in cut("b..b", "..#.")  # two squares open on it
    assert ROWS not in cut("....", "####")  # a row of blocks is no box
    assert ROWS not in cut("bb.b", "r.#.")  # it has a bar of its own
    numbered = [*NUMBERS, [3, 2, 9]]
    assert ROWS not in [grid for grid, _ in typed.without_strip([*ROWS[:2], "bb.b", "..#."], numbered)]


if __name__ == "__main__":
    _calls.run(globals())
