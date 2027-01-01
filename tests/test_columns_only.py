"""A diagram whose lights are its columns alone (`columnsOnly`, Listener 1776)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import apply_solution  # noqa: E402
import puzzle_integrity  # noqa: E402
import reconstruct_grid  # noqa: E402


def puzzle():
    return {"id": "listener-1", "dimensions": {"cols": 2, "rows": 3}, "noNumbers": True, "columnsOnly": True,
            "edgeLabels": {"top": {"labels": ["A", "B"]}}, "bars": ["r.", "bb", ".."],
            "entries": [{"number": x + 1, "direction": "down", "position": {"x": x, "y": 0}, "length": 3,
                         "label": name, "clue": {"text": "xyz"}} for x, name in enumerate("AB")]}


class ColumnsOnly(unittest.TestCase):
    def test_the_columns_are_the_only_lights_whatever_is_ruled(self):
        self.assertIsNone(puzzle_integrity.columns_fault(puzzle()))
        self.assertEqual(sorted(reconstruct_grid.lights_from_grid(reconstruct_grid.grid_of(puzzle()))),
                         [(1, "down", 3), (2, "down", 3)])
        self.assertEqual(apply_solution.check_geometry(puzzle()), [])

    def test_a_column_left_out_or_misnamed_is_refused(self):
        short = puzzle()
        short["entries"].pop()
        misnamed = puzzle()
        misnamed["entries"][1]["label"] = "C"
        for bad in (short, misnamed):
            self.assertIsNotNone(puzzle_integrity.columns_fault(bad))


if __name__ == "__main__":
    unittest.main()
