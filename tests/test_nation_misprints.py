"""nation_images.misprints: a picture that numbers as the clue list does but
differs in printed counts is accepted by how many, symmetric or not
(Crossword Classic 14 prints five wrong over a symmetric picture; 3442's and
3529's pictures are asymmetric with two and one)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import nation_images as ni  # noqa: E402
import reconstruct_grid as rg  # noqa: E402

SYMMETRIC = ("...#.",
             ".#.#.",
             ".....",
             ".#.#.",
             ".#...")
ASYMMETRIC = ("...#.",
              ".#.#.",
              ".....",
              ".#.#.",
              ".....")


def lights_for(grid, wrong=()):
    """across, down as fetch_nation lights, the printed lengths those of the
    grid but for {(number, direction): printed} in `wrong`."""
    out = {"across": [], "down": []}
    for n, d, length in rg.lights_from_grid(grid):
        out[d].append([n, wrong.get((n, d), length), "plain", {"clue": "x", "enumeration": str(length)}])
    return out["across"], out["down"]


class Misprints(unittest.TestCase):
    def test_strict_fit_is_empty(self):
        across, down = lights_for(SYMMETRIC)
        self.assertEqual(ni.misprints(SYMMETRIC, across, down, []), [])

    def test_symmetric_picture_takes_three_misprints(self):
        got = {(n, d): length for n, d, length in rg.lights_from_grid(SYMMETRIC)}
        keys = sorted(got)[:3]
        across, down = lights_for(SYMMETRIC, {k: got[k] + 1 for k in keys})
        self.assertEqual(len(ni.misprints(SYMMETRIC, across, down, [])), 3)

    def test_symmetric_picture_refuses_four_unless_recorded(self):
        got = {(n, d): length for n, d, length in rg.lights_from_grid(SYMMETRIC)}
        keys = sorted(got)[:4]
        across, down = lights_for(SYMMETRIC, {k: got[k] + 1 for k in keys})
        self.assertIsNone(ni.misprints(SYMMETRIC, across, down, []))
        self.assertEqual(len(ni.misprints(SYMMETRIC, across, down, [], recorded=set(keys))), 4)

    def test_asymmetric_picture_takes_two_not_three(self):
        got = {(n, d): length for n, d, length in rg.lights_from_grid(ASYMMETRIC)}
        keys = sorted(got)
        across, down = lights_for(ASYMMETRIC, {k: got[k] + 1 for k in keys[:2]})
        self.assertEqual(len(ni.misprints(ASYMMETRIC, across, down, [])), 2)
        across, down = lights_for(ASYMMETRIC, {k: got[k] + 1 for k in keys[:3]})
        self.assertIsNone(ni.misprints(ASYMMETRIC, across, down, []))

    def test_misnumbered_picture_is_refused(self):
        across, down = lights_for(SYMMETRIC)
        self.assertIsNone(ni.misprints(ASYMMETRIC, across[:-1], down, []))

    def test_linked_light_length_is_not_a_misprint(self):
        across, down = lights_for(ASYMMETRIC)
        across[0][2] = "linked"
        across[0][1] += 3          # the mirror's guess, not a printed count
        self.assertEqual(ni.misprints(ASYMMETRIC, across, down, []), [])


if __name__ == "__main__":
    unittest.main()
