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
    print("ok")


if __name__ == "__main__":
    main()
