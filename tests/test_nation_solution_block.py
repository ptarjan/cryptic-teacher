"""fetch_nation reads a Crossword Classic page's own solution block, and a
recorded PRINTED_COUNT_WRONG row sets the light's length from it (nation-11:
the page prints TIBER as (7) and RESERVOIR as (8))."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fetch_nation as fn  # noqa: E402

PAGE = ("<p class=\"hidden\">ACROSS--1 BRICABRAC; 6 TIBER; 9 ANDIRON: 10 NEEDLES. <br /><br /> "
        "DOWN--1 BOAST; 8 RESERVOIR; 15 and 20 EAST INDIA COMPANY ; 17 OLD; 6 DRAB; 6 NUANCE. </p>")


def light(n, length, enum, source="plain"):
    return [n, length, source, {"clue": "x", "enumeration": enum}]


class SolutionBlock(unittest.TestCase):
    def test_reads_numbers_and_letters(self):
        block = fn.solution_block(PAGE)
        self.assertEqual(block["across"][6], "TIBER")
        self.assertEqual(block["across"][9], "ANDIRON")
        self.assertEqual(block["down"][8], "RESERVOIR")
        self.assertEqual(block["down"][15], "EASTINDIACOMPANY")

    def test_duplicate_number_is_a_typo_left_out(self):
        self.assertNotIn(6, fn.solution_block(PAGE)["down"])

    def test_no_block_no_answer(self):
        self.assertIsNone(fn.solution_block("<p>nothing</p>"))

    def test_recorded_misprints_set_the_length(self):
        across = [light(1, 9, "9"), light(6, 7, "7"), light(9, 7, "7")]
        down = [light(8, 8, "8")]
        left = fn.apply_solution_counts("nation-11", PAGE, across, down)
        self.assertEqual([lg[1] for lg in across], [9, 5, 7])
        self.assertEqual(down[0][1], 9)
        self.assertEqual(left, [])

    def test_unrecorded_disagreement_is_reported_not_applied(self):
        across = [light(6, 7, "7")]
        left = fn.apply_solution_counts("nation-99999", PAGE, across, [])
        self.assertEqual(across[0][1], 7)
        self.assertEqual(left, [(6, "across", "7", "TIBER")])


class Nation3189(unittest.TestCase):
    def test_one_table_holds_the_misprint(self):
        import fetch_puzzle
        import puzzle_integrity
        self.assertEqual(fetch_puzzle.printed_count_wrong("nation-3189", "12-across", "7"), "6")
        self.assertFalse([k for k in puzzle_integrity.PUBLISHED_WRONG if k[0] == "nation-3189"])


if __name__ == "__main__":
    unittest.main()
