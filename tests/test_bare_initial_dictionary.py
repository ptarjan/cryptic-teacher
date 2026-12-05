"""bareInitial reads the abbreviation dictionary itself, not only the table of the senses a clue has used."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate_annotations as V
import build_abbreviations as ba


def leaf_tree(word, letter):
    return {"op": "charade", "parts": [{"words": word, "gives": letter}, {"words": "cat", "gives": "CAT"}]}


class BareInitialDictionary(unittest.TestCase):
    def test_every_listed_one_letter_sense_of_six_letters_passes(self):
        listed = [(w, k) for w, k in ba.dictionary()
                  if len(k) == 1 and len(w) >= V.BARE_INITIAL_MIN_LETTERS and " " not in w and w.upper().startswith(k)]
        self.assertTrue(listed)
        for w, k in listed:
            self.assertEqual(V.bare_initials(leaf_tree(w, k)), 0, (w, k))

    def test_named_senses(self):
        for w, k in (("ketamine", "K"), ("denarius", "D"), ("substantive", "N"), ("dimensional", "D"), ("father", "F")):
            if (w, k) in set(ba.dictionary()) and w.upper().startswith(k):
                self.assertEqual(V.bare_initials(leaf_tree(w, k)), 0, (w, k))

    def test_dictionary_senses_added_with_a_source(self):
        for w, k in (("rontgen", "R"), ("Raumur's", "R"), ("imaginary", "I"), ("incomplete", "I"),
                     ("laevo-rotatory", "L"), ("Quartermaster's", "Q"), ("Quiller-Couch", "Q")):
            self.assertEqual(V.bare_initials(leaf_tree(w, k)), 0, (w, k))

    def test_only_a_units_plural_reads_its_symbol(self):
        for w, k in (("kronor", "K"), ("dinars", "D")):
            self.assertEqual(V.bare_initials(leaf_tree(w, k)), 0, (w, k))

    def test_a_word_in_no_lexicon_is_still_flagged(self):
        for w, k in (("humidity", "H"), ("distance", "D"), ("ungraded", "U"), ("southerner", "S"),
                     ("follows", "F"), ("grande", "G"), ("runner", "R"), ("reversed", "R")):
            self.assertEqual(V.bare_initials(leaf_tree(w, k)), 1, (w, k))
        self.assertEqual(V.bare_initials(leaf_tree("fastidious", "F")), 1)  # favourite F is the owner's pick (round 23)
        self.assertEqual(V.bare_initials(leaf_tree("damnedest", "D")), 1)


class UsageLexiconCannotLoosen(unittest.TestCase):
    """The daily rebuild feeds our own hints into blocks.json (runner R: 12, damned D: 3 on 12-05); a
    pair only the live usage lexicon holds must not switch the refusal off."""

    def test_usage_only_pairs_do_not_pass(self):
        import validate_shape_base as base
        import validate_shape_inside as inside
        pairs, usage = base._attested()
        grown = {**usage, "RUNNER": {"R": 12}, "DAMNED": {"D": 3}}
        saved = base._attested, inside._attested
        base._attested = inside._attested = lambda: (pairs, grown)
        try:
            for w, k in (("runner", "R"), ("damned", "D")):
                self.assertEqual(V.bare_initials(leaf_tree(w, k)), 1, (w, k))
        finally:
            base._attested, inside._attested = saved

    def test_frozen_readings_still_pass(self):
        for w, k in (("whiskey", "W"), ("cocaine", "C"), ("kilometres", "K")):
            self.assertEqual(V.bare_initials(leaf_tree(w, k)), 0, (w, k))


if __name__ == "__main__":
    unittest.main()
