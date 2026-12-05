"""annotation._pieces places the letters a container takes in at separate spots."""
import _path  # puts tools/ on sys.path
import unittest

import annotation as A


def tree(outer, inner, whole):
    n = {"op": "container", "parts": [{"words": "o"}, {"words": "i"}]}
    o, i = n["parts"]
    return n, {id(o): outer, id(i): inner, id(n): whole}


class ScatteredPieces(unittest.TestCase):
    def test_two_letters_in_at_separate_spots(self):
        # BULLDOZER: the anagram BULDOER with L and Z dropped in apart
        n, got = tree("BULDOER", "LZ", "BULLDOZER")
        self.assertEqual(A._pieces(n, got), ["BU", "L", "LDO", "Z", "ER"])

    def test_unending(self):
        n, got = tree("UNNING", "ED", "UNENDING")
        self.assertEqual(A._pieces(n, got), ["UN", "E", "N", "D", "ING"])

    def test_one_run_still_uses_the_first_gap(self):
        n, got = tree("PER", "AM", "PAMER")
        self.assertEqual(A._pieces(n, got), ["P", "AM", "ER"])

    def test_letters_that_do_not_make_the_answer_are_still_refused(self):
        n, got = tree("UNNING", "ED", "UNENDXNG")
        with self.assertRaises(StopIteration):
            A._pieces(n, got)

    def test_a_letter_at_an_end_is_not_inside(self):
        self.assertIsNone(A.scatter_positions("ABC", "XY", "ABXCY"))
        self.assertIsNone(A.scatter_positions("ABC", "XY", "XABYC"))


if __name__ == "__main__":
    unittest.main()
