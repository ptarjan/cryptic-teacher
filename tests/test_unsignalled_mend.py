"""A Times anagram to 1959 with no signal word: the declaring note is read off the model's own leaves
(apply_annotations.landed), and the noIndicator finding names the leaf and note to write."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import apply_annotations
import validate_annotations as V
from validate_shape_ops import NO_SIGNAL_NOTE, unsignalled_anagrams


def land(wp, notes, clue, answer, definition, date="1953-05-01"):
    entry = {"number": 3, "direction": "down", "solution": answer, "clue": {"text": clue}}
    puzzle = {"id": "times-7318", "series": "times", "date": date, "entries": [entry]}
    errors = []
    new = apply_annotations.landed({"def": definition, "wp": wp, "notes": notes}, entry, [entry], "3-down",
                                   errors, puzzle)
    assert new is not None, errors
    return new


def found(ann, clue, answer, unsignalled=True):
    return [w for w in V.shape_warnings("3D", ann, clue, answer, unsignalled) if V.NO_INDICATOR in w]


ORC = ("This orc's no flyer", "OSTRICH", "no flyer")
OBE = ("O.B.E. dress in the garden", "ROSEBEDS", "in the garden")


class Mend(unittest.TestCase):
    def test_a_leaf_that_only_left_off_the_possessive(self):
        ann = land("ana([This orc's]THISORC)", {"This orc's": NO_SIGNAL_NOTE}, *ORC)
        self.assertEqual(ann["wordplay"]["parts"], [{"words": "This orc", "at": 0, "note": NO_SIGNAL_NOTE}])
        self.assertTrue(unsignalled_anagrams(ann["wordplay"]))

    def test_a_leaf_that_repeats_its_own_letters(self):
        ann = land("ana([O.B.E.]OBE + [dress])", {"dress": NO_SIGNAL_NOTE}, *OBE)
        self.assertTrue(unsignalled_anagrams(ann["wordplay"]))
        self.assertFalse(found(ann, OBE[0], OBE[1]))

    def test_never_added_where_the_model_did_not_write_it(self):
        ann = land("ana([O.B.E.]OBE + [dress])", {}, *OBE)
        self.assertFalse(unsignalled_anagrams(ann["wordplay"]))
        self.assertTrue(found(ann, OBE[0], OBE[1]))

    def test_not_after_the_era(self):
        ann = land("ana([This orc's]THISORC)", {"This orc's": NO_SIGNAL_NOTE}, *ORC, date="2020-05-01")
        self.assertEqual(ann["wordplay"]["parts"][0]["gives"], "THISORC")


class Message(unittest.TestCase):
    def test_names_the_leaf_and_note(self):
        ann = land("ana([O.B.E.]OBE + [dress])", {}, *OBE)
        said = found(ann, OBE[0], OBE[1])[0]
        self.assertIn("`ana([O.B.E. dress])`", said)
        self.assertIn('{"O.B.E. dress": "' + NO_SIGNAL_NOTE + '"}', said)
        self.assertNotIn("ana(", found(ann, OBE[0], OBE[1], unsignalled=False)[0])
        errors = V.backlog_errors("times-7318", [said], {"wordplay.noIndicator": {}})
        self.assertIn('{"O.B.E. dress"', errors[0])


if __name__ == "__main__":
    unittest.main()
