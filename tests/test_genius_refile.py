import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import apply_blog_answers
import genius_puzzles


class Unanswered(unittest.TestCase):
    def check(self, entries):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "genius-1.json"
            p.write_text(json.dumps({"entries": entries}))
            return genius_puzzles.unanswered(p)

    def test_no_answers_is_unanswered(self):
        self.assertTrue(self.check([{"number": 1}, {"number": 2, "solution": " "}]))

    def test_one_answer_is_answered(self):
        self.assertFalse(self.check([{"number": 1, "solution": "TAIL"}]))


class Setter(unittest.TestCase):
    ENTRIES = [{"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}, "solution": "CAT"},
               {"number": 1, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}, "solution": "COW"}]

    def post(self, title):
        return {"title": {"rendered": title}, "content": {"rendered": "<p>This month.</p>"}}

    def refresh(self, title):
        """The outcome and the puzzle written when a model-solved Genius is graded by a post titled `title`."""
        puzzle = {"id": "genius-999", "number": 999, "date": "2015-01-05", "entries": copy.deepcopy(self.ENTRIES),
                  "solutions": {"origin": "model", "model": "opus", "date": "2026-01-01"}}
        rows = [("across", 1, "CAT"), ("down", 1, "COW")]
        rec = {"link": "https://example.test/post", "date": "2015-02-01", "blog": "fifteensquared",
               "readings": [rows], "rows": rows, "post": self.post(title)}
        wrote = []
        with mock.patch.object(apply_blog_answers, "write_puzzle_file", lambda path, p: wrote.append(p)):
            outcome = apply_blog_answers.grade_post(None, puzzle, [rec], False, lambda line: None)
        return outcome, wrote

    def test_the_setter_after_a_comma(self):
        self.assertEqual(genius_puzzles.post_setter(self.post("Guardian Genius 149, Jack")), "Jack")

    def test_a_refresh_from_model_answers_carries_the_setter(self):
        outcome, wrote = self.refresh("Guardian Genius 999, Jack")
        self.assertEqual(outcome, "graded")
        self.assertEqual(wrote[0]["setter"], "Jack")
        self.assertEqual(wrote[0]["solutions"]["blog"], "fifteensquared")
        self.assertNotIn("model", wrote[0]["solutions"])

    def test_a_post_naming_no_setter_is_said_and_not_filed(self):
        self.assertEqual(self.refresh("Genius 999"), (genius_puzzles.NO_SETTER, []))


if __name__ == "__main__":
    unittest.main()
