import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import azed_solution_grid as s


class SolutionGrid(unittest.TestCase):
    def test_heading_names_the_puzzle_in_a_merged_line(self):
        t = "Azed  No. 2,483 Plain Azed No. 2,480 solution & notes"
        self.assertEqual([m.groups() for m in s.HEADING.finditer(t)], [("2", "480")])

    def test_cell_pitch_is_the_smallest_gap(self):
        self.assertEqual(s.cell_pitch([592.6, 608.2, 622.8, 653.0]), 15.0)

    def test_fill_spells_lights_off_the_rows(self):
        puzzle = {"entries": [
            {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3},
            {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 2}]}
        fill = s.fill_of(puzzle, ["CAT", "OXE"])
        self.assertEqual(sorted(fill.values()), ["CAT", "CO"])


if __name__ == "__main__":
    unittest.main()
