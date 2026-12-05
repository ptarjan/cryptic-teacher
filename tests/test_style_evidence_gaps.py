"""tools/style_evidence_gaps.py: the counts behind docs/STYLE_PROFILES.md 2.5 (synthetic annotations only)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import style_evidence_gaps as G


def ana(text, fodder, ind=None):
    at = text.index(fodder)
    node = {"op": "anagram", "parts": [{"words": fodder, "at": at, "gives": fodder.replace(" ", "").upper()}]}
    if ind:
        node["indicators"] = [{"text": ind, "at": text.index(ind)}]
    return {"definitions": [{"text": text.split()[0], "at": 0}], "wordplay": node}


class GapFacts(unittest.TestCase):
    def test_no_indicator(self):
        got = G.gap_facts(ana("Council I want", "I want"), "Council I want")
        self.assertEqual((got.get("anagramClues"), got.get("anagramNone")), (1, 1))

    def test_question_mark_only(self):
        got = G.gap_facts(ana("Council I want?", "I want"), "Council I want?")
        self.assertEqual((got.get("anagramClues"), got.get("anagramMarkNf")), (1, 1))

    def test_indicated(self):
        got = G.gap_facts(ana("Council wild I want", "I want", "wild"), "Council wild I want")
        self.assertEqual(got.get("anagramClues"), 1)
        self.assertNotIn("anagramNone", got)


class Shapes(unittest.TestCase):
    def test_shape_of(self):
        v = {"for", "a", "the", "is"}
        self.assertEqual(G.shape_of("to induce", v), "to+verb")
        self.assertEqual(G.shape_of("should fetch", v), "modal+verb")
        self.assertEqual(G.shape_of("worth", v), "worth")
        self.assertEqual(G.shape_of("in search of", v), "in..of")
        self.assertEqual(G.shape_of("pronto", v), "other")

    def test_runs(self):
        self.assertEqual(G._runs("'to induce' (induce); \"it's here\" (here)"), ["to induce", "it's here"])


if __name__ == "__main__":
    unittest.main()
