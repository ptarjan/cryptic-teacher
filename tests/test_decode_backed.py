"""read_framed refuses another lattice's word against the lead lattice's sure letters (sure_clashes, CLASH_MAX), and
clash_lights names the kept lights the classifier reads otherwise the same way (telegraph-12890's PULE for STYE, whose S, T, V the
lead lattice read surely)."""
import unittest

import numpy as np

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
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
STYE = probs_for([{"S": .93}, {"T": .95}, {"V": .59, "Y": .28}, {"E": 1.0}])


class SureClashes(unittest.TestCase):
    def test_counts_cells_the_lead_reads_surely_otherwise(self):
        self.assertEqual(t.sure_clashes("PULE", ["S", "T", "V", "E"]), 3)
        self.assertEqual(t.sure_clashes("STYE", ["S", "T", "V", "E"]), 1)
        self.assertEqual(t.sure_clashes("PULE", [None, None, None, "E"]), 0)

    def test_two_are_refused(self):
        self.assertGreaterEqual(t.sure_clashes("PULE", ["S", "T", None, None]), t.CLASH_MAX)
        self.assertLess(t.sure_clashes("PULE", ["S", None, None, None]), t.CLASH_MAX)


class ClashLights(unittest.TestCase):
    def test_a_word_the_classifier_reads_otherwise_in_two_cells(self):
        self.assertEqual(fa.clash_lights(LIGHTS, {(1, "across"): "PULE"}, STYE), {(1, "across")})

    def test_one_misread_cell_is_no_clash(self):
        # STYE read STVE: only the Y is another letter, as the lead lattice's sure V is one cell
        self.assertEqual(fa.clash_lights(LIGHTS, {(1, "across"): "STYE"}, STYE), set())

    def test_a_weak_classifier_clashes_with_nothing(self):
        weak = probs_for([{"X": .3, "P": .2}, {"Q": .3, "U": .2}, {"Z": .3, "L": .2}, {"E": .4}])
        self.assertEqual(fa.clash_lights(LIGHTS, {(1, "across"): "PULE"}, weak), set())


if __name__ == "__main__":
    unittest.main()
