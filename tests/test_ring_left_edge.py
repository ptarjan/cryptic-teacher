"""RING_LEFT_CUT / TELE_RULE_GUTTER / RING_EVEN_COLUMN (Gale Telegraph 1942-43, 1942-11-24: three clue columns over a grid, no list parsed):
a thin rule inside the gutter left of the first column no longer hides the gutter from tele_left_edge (its numbers hang left of the
window's edge), and a middle column with two clean clue starts between two kept columns is a column (ring_start_columns)."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
from PIL import Image, ImageDraw


def page(rule):
    img = Image.new("L", (3296, 400), 255)
    draw = ImageDraw.Draw(img)
    draw.rectangle((1000, 0, 1279, 399), fill=0)  # the neighbour column's print
    if rule:
        draw.rectangle((1288, 0, 1290, 399), fill=0)  # a 3 px rule in the gutter, blank 8 px either side
    draw.rectangle((1299, 0, 1700, 399), fill=0)  # the clue column, its numbers hanging at its left edge
    return img


if __name__ == "__main__":
    grid = (1250, 300, 2050, 390)
    # the same gutter without its rule: a 19 px blank run, found (the edge is the gutter's, not the window's 1320)
    plain = fa.tele_left_edge(page(False), 1320, 0, grid)
    assert 1270 <= plain <= 1299, plain
    # with the rule the two 8 px runs are each under the gap (14): the rule is the gutter's own, the same edge is found
    ruled = fa.tele_left_edge(page(True), 1320, 0, grid)
    assert ruled == plain, (ruled, plain)
    # bridge_rules: a run no wider than the rule with blank room both sides goes; print and a rule with no room stay
    ink = [0.0] * 20 + [0.3] * 3 + [0.0] * 20 + [0.3] * 40 + [0.0] * 2 + [0.3] * 2 + [0.3] * 30
    out = fa.bridge_rules(ink, 3, 4)
    assert out[20:23] == [0.0] * 3 and out[43:83] == ink[43:83] and out[85:87] == ink[85:87], out
    # ring_even_columns: two starts midway between two kept columns make a column; two far from the middle do not
    assert fa.ring_even_columns([3579, 4294], [[3946, 3947]]) == [3579, 3946, 4294]
    assert fa.ring_even_columns([3579, 4294], [[3700, 3701]]) == [3579, 4294]
    assert fa.ring_even_columns([3579], [[3946]]) == [3579]
    # ring_start_columns on the 1942-11-24 starts: three columns, the middle with two clean starts
    words = [(x, 4700 + 25 * i, x + 280, 4720 + 25 * i, f"{i + 1} Clue words") for x, n in ((3580, 5), (3946, 2), (4311, 6)) for i in range(n)]
    cols = fa.ring_start_columns(words, 3558, 4621)
    assert [a for a, _ in cols] == [3580, 3946, 4311], cols
    print("ok")
