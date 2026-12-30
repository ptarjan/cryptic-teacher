#!/usr/bin/env python3
"""black_cells: a made-up 4x4 page with a black square, a tinted one and a corner the grid leaves out."""
import unittest

import numpy as np

import _path  # puts tools/ on sys.path
import black_cells

AT = [20 + 40 * i for i in range(5)]


def page():
    gray = np.full((200, 200), 235, np.uint8)
    for a in AT:
        gray[a - 1:a + 2, 20:181] = 20
        gray[20:181, a - 1:a + 2] = 20
    gray[60:100, 60:100] = 20       # (1, 1) black
    gray[101:139, 101:139] = 170    # (2, 2) tinted
    gray[0:58, 142:200] = 235       # (3, 0) left out of the grid
    gray[58:62, 140:182] = 20
    gray[18:61, 138:142] = 20
    return gray


def puzzle(*shut):
    cells = [{"x": x, "y": y} for y in range(4) for x in range(4) if (x, y) not in shut]
    return {"dimensions": {"cols": 4, "rows": 4}, "bars": ["...."] * 4, "entries": [], "unclued": [{"cells": cells}]}


class BlackCells(unittest.TestCase):
    def held(self, p):
        return black_cells.why_held(p, [(page(), (AT, AT), None)])

    def test_printed_grid_passes(self):
        self.assertIsNone(self.held(puzzle((1, 1), (3, 0))))

    def test_black_square_left_open(self):
        self.assertIn("the puzzle has open, (x, y) [(1, 1)]", self.held(puzzle((3, 0))))

    def test_marked_shaded_square_may_print_dark(self):
        p = puzzle((3, 0))
        self.assertIsNone(self.held({**p, "marked": [{"x": 1, "y": 1, "shaded": True}]}))
        self.assertIsNotNone(self.held({**p, "marked": [{"x": 1, "y": 1, "circle": True}]}))
        self.assertIsNotNone(self.held({**p, "marked": [{"x": 2, "y": 2, "shaded": True}]}))

    def test_white_square_drawn_black_and_tint_is_white(self):
        self.assertIn("the page prints white, (x, y) [(2, 2)]", self.held(puzzle((1, 1), (3, 0), (2, 2))))

    def test_blank_area_is_not_black(self):
        p = puzzle((1, 1), (3, 0), (2, 2))
        p["blank"] = ["....", "....", "..o.", "...."]
        self.assertIsNone(self.held(p))
        p["blank"] = ["....", "....", "..s.", "...."]   # printed as a square, in no light
        self.assertIsNone(self.held(p))

    def test_enclosed_white_cell_is_drawn_white(self):
        p = puzzle((1, 1), (3, 0), (2, 2))
        p["bars"] = ["....", "..b.", ".r+.", "...."]
        self.assertIsNone(self.held(p))
        self.assertEqual(p["blank"], ["....", "....", "..o.", "...."])

    def test_grid_with_other_bars_is_not_the_puzzle_s(self):
        self.assertTrue(black_cells.bars_alike(puzzle(), ["...."] * 4))
        self.assertFalse(black_cells.bars_alike(puzzle(), ["rr..", "....", "....", "...."]))


if __name__ == "__main__":
    unittest.main()
