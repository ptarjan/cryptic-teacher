"""classified_reads takes a listed word only where the classifier's own letters back it (unbacked_decode), and
read_framed refuses a weaker lattice's word against the lead lattice's sure letters (sure_clashes).
times-2700's DEARDEAR (print REAPPEAR), times-581's SECERNENT (LODGEMENT), telegraph-12890's PULE (STYE)."""
import unittest

import numpy as np

import _path  # puts tools/ on sys.path
import trove_solution_ocr as t


def probs_for(rows):
    """{(0, i): 26 probabilities} for a one-row grid: `rows` gives each cell {letter: p}, every other letter 1e-4."""
    out = {}
    for i, row in enumerate(rows):
        p = np.full(26, 1e-4)
        for ch, v in row.items():
            p[t.AZ.index(ch)] = v
        out[(0, i)] = p
    return out


CELLS = [(0, i) for i in range(4)]
LIGHTS = {(1, "across"): CELLS}


class DecodeBacked(unittest.TestCase):
    def test_word_the_classifier_reads_is_taken(self):
        # STYE, its Y read V at .59 over Y's .28: the classifier's own letters nearly spell it
        probs = probs_for([{"S": .93}, {"T": .95}, {"V": .59, "Y": .28}, {"E": 1.0}])
        got = t.classified_reads(LIGHTS, {}, probs)
        self.assertEqual(got, {(1, "across"): "STYE"})
        self.assertLess(t.decode_gap(CELLS, probs, {}, "STYE"), t.VETO_MARGIN)

    def test_word_the_classifier_does_not_read_is_left_blank(self):
        # TALE wins every listed rival by far, but its T, A, L sit at .02 under the classifier's X, Q, Z at .6
        probs = probs_for([{"X": .6, "T": .02}, {"Q": .6, "A": .02}, {"Z": .6, "L": .02}, {"E": .6}])
        self.assertEqual(t.decoded(CELLS, probs, {})[0], "TALE")
        self.assertGreaterEqual(t.decode_gap(CELLS, probs, {}, "TALE"), t.VETO_MARGIN)
        self.assertTrue(t.unbacked_decode(CELLS, probs, {}, "TALE"))
        self.assertEqual(t.classified_reads(LIGHTS, {}, probs), {})

    def test_held_cells_count_for_nothing(self):
        probs = probs_for([{"X": .6, "T": .02}, {"Q": .6, "A": .02}, {"Z": .6, "L": .02}, {"E": .6}])
        held = {(0, 0): "T", (0, 1): "A", (0, 2): "L"}
        self.assertFalse(t.unbacked_decode(CELLS, probs, held, "TALE"))

    def test_unbacked_lights_names_the_light(self):
        probs = probs_for([{"X": .6, "T": .02}, {"Q": .6, "A": .02}, {"Z": .6, "L": .02}, {"E": .6}])
        self.assertEqual(t.unbacked_lights(LIGHTS, {(1, "across"): "TALE"}, probs), {(1, "across")})
        good = probs_for([{"T": .9}, {"A": .9}, {"L": .9}, {"E": .9}])
        self.assertEqual(t.unbacked_lights(LIGHTS, {(1, "across"): "TALE"}, good), set())


class SureClashes(unittest.TestCase):
    def test_counts_cells_the_lead_reads_surely_otherwise(self):
        self.assertEqual(t.sure_clashes("PULE", ["S", "T", "V", "E"]), 3)
        self.assertEqual(t.sure_clashes("STYE", ["S", "T", "V", "E"]), 1)
        self.assertEqual(t.sure_clashes("PULE", [None, None, None, "E"]), 0)

    def test_two_are_refused(self):
        self.assertGreaterEqual(t.sure_clashes("PULE", ["S", "T", None, None]), t.CLASH_MAX)
        self.assertLess(t.sure_clashes("PULE", ["S", None, None, None]), t.CLASH_MAX)


if __name__ == "__main__":
    unittest.main()
