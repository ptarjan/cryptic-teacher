import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fetch_puzzle


class RedactedClue(unittest.TestCase):
    def test_schema_and_key_order_know_it(self):
        schema = json.loads((ROOT / "tools/data/puzzle.schema.json").read_text())
        self.assertEqual(schema["$defs"]["clue"]["properties"]["redacted"]["const"], True)
        self.assertIn("redacted", fetch_puzzle.CLUE_KEYS)

    def test_genius_265_wholly_redacted_clue_is_marked(self):
        puzzle = json.loads((ROOT / "puzzles/genius/2025/genius-265.json").read_text())
        clue = next(e for e in puzzle["entries"] if (e["number"], e["direction"]) == (5, "down"))["clue"]
        self.assertEqual(clue, {"enumeration": "12", "missing": True, "redacted": True})
        self.assertIn("redact", puzzle["preamble"].lower())


if __name__ == "__main__":
    unittest.main()
