"""key_fit: a key is judged by whether its clues prove it (hidden word, full anagram), compared with the clues of
the puzzles printed nearby: tls-125 held the key of tls-128 (same grid), under clues that prove GREATHEART."""
import unittest

import _path  # puts tools/ on sys.path
import key_fit


def entry(number, direction, clue, answer=None):
    e = {"number": number, "direction": direction, "length": len(answer or "XXXXX"), "clue": {"text": clue}}
    if answer:
        e["solution"] = answer
    return e


class Proves(unittest.TestCase):
    def test_anagram(self):
        self.assertTrue(key_fit.proves("Christiana's companion let Mad Hatter rage", "GREATHEART"))
        self.assertFalse(key_fit.proves("Christiana's companion let Mad Hatter rage", "BRONXCHEER"))

    def test_hidden_forwards_and_backwards(self):
        self.assertTrue(key_fit.proves("Some of the larger boats hide (5)", "GERBO"))
        self.assertTrue(key_fit.proves("Drawn back, the lemon deal", "LAEDNOMEL"))

    def test_inside_one_word_or_short_says_nothing(self):
        self.assertFalse(key_fit.proves("Teachers are paid", "TEACH"))
        self.assertIsNone(key_fit.proves("Some of the cat", "CAT"))


class Belongs(unittest.TestCase):
    def setUp(self):
        # three lights each; the held key is the neighbour's
        self.own_clues = [
            entry(1, "across", "Christiana's companion let Mad Hatter rage", "BRONXCHEER"),
            entry(2, "down", "Go in. Chinese Charlie's inside, delightful fellow", "OSTRACISE"),
            entry(3, "down", "A fuddled Trim wed in Buchan novel", "BRETHARTE"),
            entry(4, "down", "Passed on song with woodwind setting", "ENCODED"),
        ]
        self.other = [
            entry(1, "across", "Borough dialect I note returns a vulgar sound"),
            entry(2, "down", "Raise cost somehow to exclude from one's group"),
            entry(3, "down", "The rare TB contracted by American poet-consul"),
            entry(4, "down", "Aim to bind Catholic poem is made secret"),
        ]
        # the right key for the neighbour's clues: OSTRACISE is "Raise cost" anagram, BRETHARTE hides in "rare TB"
        for e, n in zip(self.other, (10, 9, 9, 7)):
            e["length"] = n

    def test_names_the_neighbour_whose_clues_prove_the_key(self):
        found = key_fit.belongs_to(self.own_clues, {"tls-128": self.other, "tls-129": []})
        self.assertIsNotNone(found)
        self.assertEqual(found[0], "tls-128")
        self.assertGreater(found[1], found[2])

    def test_own_clues_proving_the_key_keep_it(self):
        right = [entry(1, "across", "Christiana's companion let Mad Hatter rage", "GREATHEART"),
                 entry(2, "down", "Go in. Chinese Charlie's inside, delightful fellow", "OSTRACISE")]
        found = key_fit.belongs_to(right, {"tls-128": self.other})
        self.assertIsNone(found)

    def test_judge_refuses_a_key_nothing_proves(self):
        plain = [entry(1, "across", "Plain definition", "BRONXCHEER")]
        self.assertEqual(key_fit.judge(plain, {"tls-2": plain}, require_proof=True)[0], False)
        self.assertEqual(key_fit.judge(plain, {}, require_proof=True)[0], True)   # no other puzzle could own it
        self.assertEqual(key_fit.judge(plain, {})[0], True)

    def test_judge_names_the_owner(self):
        ok, why = key_fit.judge(self.own_clues, {"tls-128": self.other})
        self.assertFalse(ok)
        self.assertIn("tls-128", why)

    def test_a_reprint_that_fits_both_is_not_moved(self):
        both = [entry(2, "down", "Raise cost somehow to exclude from one's group", "OSTRACISE"),
                entry(3, "down", "The rare TB contracted by American poet-consul", "BRETHARTE")]
        self.assertIsNone(key_fit.belongs_to(both, {"x-2": self.other}))

    def test_no_clue_proves_nothing(self):
        self.assertIsNone(key_fit.belongs_to([entry(1, "across", "Plain definition", "BRONXCHEER")],
                                             {"x-2": [entry(1, "across", "Another one")]}))


if __name__ == "__main__":
    unittest.main()
