import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import genius_puzzles as g
import validate_annotations as V


class MarkedClue(unittest.TestCase):
    def test_runs_of_marks_keep_their_place(self):
        pieces = [(False, "Gross,  "), (True, "$$$$"), (True, "$$"), (True, " "[:0] + "$$$"),
                  (False, " live "), (False, "bird"), (False, " (5)")]
        self.assertEqual(g.marked_clue(pieces, "Gross, live bird (5)"), "Gross, $$$$ $$ $$$ live bird (5)")

    def test_a_mark_inside_a_word_is_glued(self):
        pieces = [(False, "stunted m"), (True, "$"), (False, "ce coming"), (False, " (10)")]
        self.assertEqual(g.marked_clue(pieces, "stunted m ce coming (10)"), "stunted m$ce coming (10)")

    def test_other_words_refuse_it(self):
        pieces = [(False, "Gross, "), (True, "$$$$"), (False, " dead bird (5)")]
        self.assertIsNone(g.marked_clue(pieces, "Gross, live bird (5)"))


class SpanErrors(unittest.TestCase):
    clue = "Father, $$$$$$$ gratia, breaking wager"

    def test_the_word_has_the_marks_letters(self):
        ok = {"blocks": [{"clueFragment": "$$$$$$$", "gives": "EXEMPLI"}]}
        self.assertEqual(V.redacted_span_errors("t", ok, self.clue), [])
        short = {"blocks": [{"clueFragment": "$$$$$$$", "gives": "EXEMPL"}]}
        self.assertTrue(V.redacted_span_errors("t", short, self.clue))

    def test_part_of_a_run_or_a_mix_is_refused(self):
        mixed = {"blocks": [{"clueFragment": "Father, $$$$$$$", "gives": "EXEMPLI"}]}
        self.assertTrue(V.redacted_span_errors("t", mixed, self.clue))
        part = {"wordplay": {"words": "$$$$", "gives": "EXEM"}}
        self.assertTrue(V.redacted_span_errors("t", part, self.clue))

    def test_an_abbreviation_of_a_redacted_word_names_the_word_in_redacted(self):
        leaf = {"words": "$$$$$$$", "redacted": "EXEMPLI", "gives": "E"}
        self.assertEqual(V.redacted_span_errors("t", {"wordplay": leaf}, "Gross, $$$$$$$ bird"), [])
        short = {"words": "$$$$$$$", "redacted": "KNIGHT", "gives": "N"}
        self.assertTrue(V.redacted_span_errors("t", {"wordplay": short}, "Gross, $$$$$$$ bird"))
        bare = {"words": "$$$$$$$", "gives": "E"}
        self.assertTrue(V.redacted_span_errors("t", {"wordplay": bare}, "Gross, $$$$$$$ bird"))

    def test_a_printed_amount_is_money_not_a_redaction(self):
        ann = {"blocks": [{"clueFragment": "$1,000", "gives": "GRAND"}], "wordplay": {"words": "$1,000", "gives": "GRAND"}}
        self.assertEqual(V.redacted_span_errors("t", ann, "Fruit costing $1,000 (5)"), [])


if __name__ == "__main__":
    unittest.main()
