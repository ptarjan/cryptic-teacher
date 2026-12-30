import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import azed_solution_grid as s


class SolutionGrid(unittest.TestCase):
    def test_heading_names_the_puzzle_in_a_merged_line(self):
        t = "Azed  No. 2,483 Plain Azed No. 2,480 solution & notes"
        self.assertEqual([m.groups() for m in s.HEADING.finditer(t)], [("2", "480")])

    def test_heading_set_in_two_strings_is_read_along_its_line(self):
        page = [(585, 463.2, " Azed No. 2,628 "), (663, 463, "solution & notes"), (585, 144, "Azed No. 2,631")]
        self.assertEqual(s.heading_at(page, 2628), (585, 463.2))
        self.assertIsNone(s.heading_at(page, 2631))
        self.assertEqual(s.heading_at([(40, 700, "Azed  No. 2,483 Plain Azed No. 2,480 solution & notes")], 2480), (40, 700))

    def test_rows_are_the_evenly_spaced_run_whatever_stands_near(self):
        grid = [[100.0 - 9 * i] for i in range(5)]
        self.assertEqual(s.grid_rows([*grid, [51.0], [20.0], [16.0]], 5), grid)

    def test_a_long_string_of_cells_keeps_its_columns(self):
        word = "ABCDEFGHIJKLM"
        page = [(100, 500, "AZED 2,001 solution & notes"), (300, 476.0, "A")]      # a lone capital of the notes beside it
        page += [(100 + 10.7 * x, 480 - 9 * y, ch) for y in (0, 2) for x, ch in enumerate(word)]
        page += [(100, 471, "A B C D E F G H I J K L M")]
        real, s.page_items = s.page_items, lambda _data: page
        try:
            self.assertEqual(s.solution_letters(b"", 2001, 13, 3), ([word] * 3, ""))
        finally:
            s.page_items = real

    def test_cell_pitch_is_the_smallest_gap(self):
        self.assertEqual(s.cell_pitch([592.6, 608.2, 622.8, 653.0]), 15.0)

    def test_fill_spells_lights_off_the_rows(self):
        puzzle = {"entries": [
            {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3},
            {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 2}]}
        fill = s.fill_of(puzzle, ["CAT", "OXE"])
        self.assertEqual(sorted(fill.values()), ["CAT", "CO"])

    def test_a_right_and_left_clue_is_named_by_the_two_lights_of_its_number(self):
        lights = [{"number": n, "direction": "down", "label": label, "clue": {"lines": []}}
                  for n, label in enumerate(("1D left", "2D left", "1D right", "2D right"), 1)]
        puzzle = {"entries": lights, "offGrid": [{"heading": "Down", "label": "1", "answers": 2, "clue": {}},
                                                 {"label": "2", "answers": 2, "clue": {}}]}
        fill = dict(zip(("1-down", "2-down", "3-down", "4-down"), ("AN", "BE", "CO", "DO")))
        s.name_lines(puzzle, fill)
        self.assertEqual([e["clue"]["lines"] for e in lights], [[1], [2], [1], [2]])
        self.assertEqual((fill["1-offgrid"], fill["2-offgrid"]), ("ANCO", "BEDO"))


if __name__ == "__main__":
    unittest.main()
