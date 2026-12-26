import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import genius_posts
import genius_puzzles

CLUE = {"lights": ["1-across"], "clue": "Mice vermin’s end", "count": "3,1", "entries": ["MICE"]}
POST = "<p>Mice <b>ver</b>min”s end (3,1</p><p>Alter each answer.</p>"


class PostPrints(unittest.TestCase):
    def unsaid(self, **change):
        return genius_posts.post_prints(1, {"clues": [{**CLUE, **change}], "preamble": "Alter each answer."}, POST)

    def test_a_clue_the_post_prints(self):
        self.assertEqual(self.unsaid(), [])

    def test_an_altered_clue_or_count(self):
        self.assertEqual(self.unsaid(clue="Rice vermin's end"), ["Rice vermin's end"])
        self.assertEqual(self.unsaid(count="4"), [CLUE["clue"]])

    def test_a_paraphrased_preamble(self):
        self.assertEqual(genius_posts.post_prints(1, {"clues": [], "preamble": "Change each answer."}, POST),
                         ["Change each answer."])


class Reads(unittest.TestCase):
    def test_every_read_makes_its_grid_alone(self):
        for number, read in genius_posts.reads().items():
            with self.subTest(number):
                self.assertEqual(genius_posts.only_grid(read), read["grid"])

    def test_a_wrong_light_does_not_make_the_grid(self):
        read = copy.deepcopy(genius_posts.reads()[118])
        read["clues"][0]["entries"][0] += "S"
        self.assertNotEqual(genius_posts.only_grid(read), read["grid"])

    def test_only_a_held_read_is_lost(self):
        for number, read in genius_posts.reads().items():
            with self.subTest(number):
                self.assertEqual(bool(read.get("held")), number in genius_puzzles.LOST)


if __name__ == "__main__":
    unittest.main()
