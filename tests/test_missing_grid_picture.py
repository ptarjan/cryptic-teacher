#!/usr/bin/env python3
# An article listed without its grid.jpg is no solution and no rival, not a crash (trove_solution_ocr).
#
#     python3 tests/test_missing_grid_picture.py
"""fits_anywhere and zone_grid read a listed article's picture; one that isn't there is passed over."""
import _calls
import _path  # puts tools/ on sys.path
import trove_solution_ocr as tso

GRID = ["..#", "...", "#.."]


def test_a_solution_with_no_picture_fits_nothing(tmp_path):
    assert tso.fits_anywhere(tmp_path / "grid.jpg", GRID, [tmp_path / "other.jpg"]) is None


def test_a_missing_picture_reads_no_grid(tmp_path):
    assert tso.zone_grid(tmp_path / "grid.jpg") is None


if __name__ == "__main__":
    _calls.run(globals())
