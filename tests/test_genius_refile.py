import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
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


if __name__ == "__main__":
    unittest.main()
