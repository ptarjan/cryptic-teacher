"""A reading only the live usage lexicon holds cannot switch a refusal off, nor feed a fixer: the daily
rebuild writes our own hints into blocks.json (bear -> BRUIN, Duke -> WELLINGTON), so the rules and fixers
that judge those hints read the frozen set (tools/data/lexicons/frozen_usage), not the live file."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate_annotations as V
import validate_shape_base as base
import validate_shape_inside as inside
import fix_shape_cuts
import fix_shape_leaves
import fix_shape_notes
import fix_shape_suspects

WORDS = "zzqplorb"


class LiveOnlyPair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):   # once: the live lexicon is 85,000 words, and no test changes it
        pairs, usage = base._attested()
        cls.grown = (pairs | {(WORDS.upper(), "ZZQP"), (WORDS.upper(), "ZZQPLORBY")},
                     {**usage, WORDS.upper(): {"ZZQP": 9, "ZZQPLORBY": 9}})

    def setUp(self):
        self.saved = base._attested, V._attested, inside._attested
        base._attested = V._attested = inside._attested = lambda: self.grown
        fix_shape_notes._ABBR.clear()
        fix_shape_leaves._ABBR.clear()

    def tearDown(self):
        base._attested, V._attested, inside._attested = self.saved
        fix_shape_notes._ABBR.clear()
        fix_shape_leaves._ABBR.clear()

    def test_non_word_operand_still_refuses(self):
        tree = {"op": "deletion", "indicators": [{"text": "losing"}],
                "parts": [{"words": WORDS, "gives": "ZZQPLORBY"}, {"gives": "Y"}]}
        self.assertEqual(V.non_word_operands(tree), 1)

    def test_half_leaves_still_refuses(self):
        tree = {"op": "charade", "indicators": [{"text": "half"}],
                "parts": [{"words": WORDS, "gives": "ZZQP"}, {"words": "cat", "gives": "CAT"}]}
        self.assertEqual(V.half_leaves(tree), 1)

    def test_fixers_do_not_read_the_pair(self):
        self.assertNotIn("ZZQP", fix_shape_notes._abbr_values(WORDS))
        self.assertNotIn("ZZQP", fix_shape_leaves._abbreviations(WORDS))

    def test_cuts_fixer_reads_the_frozen_lexicon(self):
        # "Short" cuts a leaf's whole word: WHOLE is taken for it when the frozen set reads the words so, not the live one
        def cut():
            node = {"op": "deletion", "unchecked": True, "indicators": [{"text": "Short"}], "parts": [
                {"op": "charade", "parts": [{"words": WORDS, "gives": "RABBI"}, {"words": "x", "gives": "CAL"}]}]}
            return fix_shape_suspects.repair_tree(node, f"Short {WORDS} x", "RABBICAL", {"del_single": fix_shape_cuts.r_del_single})
        whole = {WORDS.upper(): {"RABBIT": 9}}
        with mock.patch.object(V, "_frozen_attested", lambda: (set(), whole)):
            tree, used = cut()
            self.assertEqual((used, tree["parts"][0]["parts"][0]["gives"]), (["del_single"], "RABBIT"))
        live = {**self.grown[1], **whole}
        with mock.patch.object(V, "_frozen_attested", lambda: (set(), {})), \
                mock.patch.object(V, "_attested", lambda: (self.grown[0], live)), \
                mock.patch.object(base, "_attested", lambda: (self.grown[0], live)):
            self.assertEqual(cut()[1], [])

    def test_hand_read_pairs_serve_only_non_word_operand(self):
        pairs = base._hand_read_pairs()
        self.assertIn(("BEAR", "BRUIN"), pairs)
        self.assertFalse(base._known_pair("bear", "BRUIN"))
        self.assertTrue(base._known_pair("bear", "BRUIN", hand=True))


if __name__ == "__main__":
    unittest.main()
