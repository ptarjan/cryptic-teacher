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


class RealFaultsStayFlagged(unittest.TestCase):
    """Four clues the shared definition let go on 12-04 though nothing signs the op: noIndicator, the
    strict reading, flags them; unindicatedBare, the lenient one, keeps its old allowances."""

    def test_two_deletions_do_not_share_an_indicator(self):
        # cryptic-29669 25a UNSHEATHE: "some of" cuts one piece; the repeated HEAT has no word
        tree = {"op": "charade", "parts": [
            {"op": "deletion", "indicators": [{"text": "some of"}],
             "parts": [{"words": "sun's heat"}, {"gives": "S"}]},
            {"op": "deletion", "parts": [{"words": "twice", "gives": "HEAT"}, {"gives": "AT"}]}]}
        self.assertEqual(V.unindicated_ops(tree), 1)
        self.assertEqual(V.unindicated_uncovered(tree), 0)

    def test_two_deletions_either_side_of_one_word_each_want_a_word(self):
        # timesclub-20266 14a THYMI
        tree = {"op": "charade", "indicators": [{"text": "directly alongside"}], "parts": [
            {"op": "deletion", "indicators": [{"text": "sandwiches"}],
             "parts": [{"words": "unhealthy"}, {"gives": "UNHEAL"}]},
            {"op": "deletion", "parts": [{"words": "mincemeat"}, {"gives": "NCEMEAT"}]}]}
        self.assertEqual(V.unindicated_ops(tree), 1)

    def test_a_question_mark_is_no_indicator(self):
        # nation-3303 8d CORONATION: first<?>(Chad) + first(Oman)
        tree = {"op": "charade", "parts": [
            {"op": "first", "indicators": [{"text": "?"}], "parts": [{"words": "Chad"}]},
            {"op": "first", "parts": [{"words": "Oman"}]}]}
        self.assertEqual(V.unindicated_ops(tree), 2)
        self.assertEqual(V.unindicated_uncovered(tree), 0)

    def test_a_long_indicator_inside_the_fodder_word_is_flagged(self):
        # cryptic-21668 25a DEPRIVE: ana([prefabrication]PRE); outrage -> RAGE stays signed
        def tree(word, gives):
            return {"op": "container", "indicators": [{"text": "in"}], "parts": [
                {"words": "place of disrepute", "gives": "DIVE"},
                {"op": "anagram", "parts": [{"words": word, "gives": gives}]}]}
        self.assertEqual(V.unindicated_ops(tree("prefabrication", "PRE")), 1)
        self.assertEqual(V.unindicated_ops(tree("outrage", "RAGE")), 0)


if __name__ == "__main__":
    unittest.main()
