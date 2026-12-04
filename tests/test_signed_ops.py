"""The two indicator rules (noIndicator, unindicatedBare) agree on which ops a clue signs without a word of their own."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate_annotations as V


def counts(tree):
    return V.unindicated_ops(tree), V.unindicated_uncovered(tree)


def holder(note):
    return {"op": "container", "parts": [{"words": "canned", "gives": "TIN", "note": note},
                                         {"words": "Provided", "gives": "IF"}]}


def picks(*indicators):
    words = ("dance", "yourself", "dizzy", "deserving")
    return {"op": "charade", "parts": [
        {"op": "first" if i == 0 else "nth", **({"n": i + 1} if i else {}), "parts": [{"words": w}],
         **({"indicators": [{"text": ind}]} if ind else {})}
        for i, (w, ind) in enumerate(zip(words, indicators))]}


class SignedOps(unittest.TestCase):
    def test_a_phrase_meaning_in_x_signs_its_container(self):
        self.assertEqual(counts(holder("canned means in a tin")), (0, 0))

    def test_a_note_that_does_not_say_in_x_leaves_it_unsigned(self):
        self.assertEqual(V.unindicated_ops(holder("a tin is a can")), 1)

    def test_a_pin_up_signs_its_reversal(self):
        tree = {"op": "reversal", "parts": [{"words": "a glamour girl", "gives": "PIN", "note": "a pin-up"}]}
        self.assertEqual(counts(tree), (0, 0))

    def test_one_indicator_signs_a_diagonal(self):
        self.assertEqual(counts(picks("Progressively", None, None, None)), (0, 0))
        self.assertGreater(V.unindicated_ops(picks(None, None, None, None)), 0)

    def test_a_lone_unsigned_op_is_still_no_indicator(self):
        self.assertEqual(V.unindicated_ops({"op": "anagram", "parts": [{"words": "Beg idol"}]}), 1)


if __name__ == "__main__":
    unittest.main()
