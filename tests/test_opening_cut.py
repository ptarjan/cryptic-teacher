"""opening_cut (QUARTER_OPENINGS): a quarter gutter set right of the next column's hung clue numbers moves left of them;
a gutter already left of them stays. Plain script, no pytest."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import file_archive_org_puzzles as fa

GRID = (0, 0, 800, 100)


def rows(edge):
    out = []
    for k in range(6):
        y = 120 + 40 * k
        out.append([(edge, y, edge + 150, y + 20, f"{20 + k} If backward at first,")])  # the next column's numbered line
        out.append([(10, y + 2, 155, y + 22, "Modest, indeed, in an")])  # the column before's line
    return out


def main():
    lines = rows(213)
    assert fa.opening_cut(lines, GRID, 223) == 212, fa.opening_cut(lines, GRID, 223)
    assert fa.opening_cut(lines, GRID, 200) == 200  # already left of the numbers
    assert fa.opening_cut([[(10, 130, 160, 150, "Modest, indeed, in an")]], GRID, 223) == 223  # no openings: unchanged
    # GLUE_NUMBER_TOKEN: a clue number glued to the neighbour line's first word ("20if") is that word, so the clean reread
    # of times-838 8 across takes the place of the held, interleaved text.
    held = "Modest, indeed, in 20if backward at first, an attractive way, to the last he is a"
    assert fa.glue_dropped(held, "Modest, indeed, in an attractive way.", ["If backward at first, to the last he is a demon."])
    assert fa.glue_tokens("in 20if the 2nd") == ["in", "if", "the", "2nd"]
    print("ok")


if __name__ == "__main__":
    main()
