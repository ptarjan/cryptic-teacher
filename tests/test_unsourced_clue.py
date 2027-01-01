"""A printed clue we do not hold (clue.unsourced): only a person's mark files a puzzle without it, no answer is
put in its place, and the hint writer works round that light alone."""
import json
import unittest
from datetime import date
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_times_puzzles
import prereset_plan
import puzzle_integrity
import puzzle_io
import reconstruct_grid
import source_rows
import times_grids
from groups import entry_id

ROOT = Path(__file__).resolve().parent.parent
GRID = ("..#..",
        ".....",
        "#...#",
        ".....",
        "..#..")
CELLS = reconstruct_grid.light_cells(GRID)
LOST = max(CELLS)
LOST_ID = f"{LOST[0]}-{LOST[1]}"
MARK = [f"{LOST[0]} {LOST[1]}"]


def post():
    """A blog post of GRID's puzzle that skips the LOST light."""
    entries = []
    for (n, d), cells in CELLS.items():
        if (n, d) != LOST:
            entries.append({"number": n, "direction": d, "clue": f"Words for {n} {d} ({len(cells)})",
                            "answer": "".join(chr(ord("A") + (y * 5 + x) % 26) for y, x in cells),
                            "enumeration": str(len(cells))})
    return {"post_id": 1, "date": "2020-01-05", "series": "Daily Cryptic", "number": 27550,
            "link": "https://timesforthetimes.co.uk/p1", "title": "", "entries": entries}


def built(settled):
    rec, _ = times_grids.amend(post(), settled)
    grid = rec.get("hand_grid") or GRID
    return file_times_puzzles.build(post(), times_grids.row(rec, grid, "unique by hand", []), "times",
                                    date(2020, 1, 4))


class UnsourcedClue(unittest.TestCase):
    def entry(self, puzzle):
        return next(e for e in puzzle["entries"] if entry_id(e) == LOST_ID)

    def marked(self):
        puzzle, why = built({1: {"_unsourced": MARK, "_grid": list(GRID)}})
        self.assertIsNone(why)
        return puzzle

    def flags(self, puzzle):
        found = []
        puzzle_integrity.check_shape(puzzle, date(2026, 12, 28), found)
        return [f[2] for f in found if f[2].startswith(LOST_ID)]

    def test_schema_and_key_order_know_it(self):
        schema = json.loads((ROOT / "tools/data/puzzle.schema.json").read_text())
        self.assertEqual(schema["$defs"]["clue"]["properties"]["unsourced"]["const"], True)
        self.assertIn("unsourced", puzzle_io.CLUE_KEYS)

    def test_a_marked_light_files_with_no_words_and_no_answer(self):
        puzzle = self.marked()
        self.assertEqual(self.entry(puzzle)["clue"], {"missing": True, "unsourced": True})
        self.assertNotIn("solution", self.entry(puzzle))
        self.assertEqual(puzzle["solutions"]["partial"], [LOST_ID])
        self.assertFalse(any("clue.unsourced" in f for f in self.flags(puzzle)))

    def test_an_unmarked_light_is_still_refused(self):
        puzzle, why = built({})
        self.assertIsNone(puzzle)
        self.assertTrue(why)

    def test_the_mark_holds_no_words_and_no_answer(self):
        for change in (lambda e: e.update(solution="AB"), lambda e: e["clue"].update(text="Some words"),
                       lambda e: e["clue"].update(redacted=True), lambda e: e["clue"].pop("missing")):
            puzzle = self.marked()
            change(self.entry(puzzle))
            self.assertTrue(any("clue.unsourced goes with" in f for f in self.flags(puzzle)))

    def test_a_light_seen_printed_without_a_clue_holds_no_words(self):
        """clue.unprinted, the other wordless light: nothing was lost, so nothing else may stand beside it."""
        for clue, fine in (({"missing": True, "unprinted": True}, True), ({"unprinted": True}, False),
                           ({"missing": True, "unprinted": True, "text": "Some words"}, False),
                           ({"missing": True, "unprinted": True, "unsourced": True}, False)):
            puzzle = self.marked()
            self.entry(puzzle)["clue"] = clue
            self.assertEqual(not any("clue.unprinted goes with" in f for f in self.flags(puzzle)), fine, clue)
        mended = source_rows.mend_found_words({"entries": [
            {"clue": {"missing": True, "unprinted": True, "text": "Some words"}}]})
        self.assertEqual(mended["entries"][0]["clue"], {"text": "Some words"})

    def test_no_solve_is_asked_for_it(self):
        puzzle = self.marked()
        self.assertFalse(puzzle_io.blank_lights_asked_again(puzzle))
        self.assertFalse(prereset_plan.cold_start_row({"id": "x", "unsourced": 1}))
        self.assertTrue(prereset_plan.cold_start_row({"id": "x"}))
        next(e for e in puzzle["entries"] if e.get("solution")).pop("solution")
        self.assertTrue(puzzle_io.blank_lights_asked_again(puzzle))

    def test_the_mark_goes_when_the_words_come(self):
        puzzle = self.marked()
        self.entry(puzzle)["clue"]["text"] = "Its own words"
        self.assertEqual(self.entry(source_rows.mend_found_words(puzzle))["clue"], {"text": "Its own words"})

    def test_a_post_that_has_the_light_needs_no_mark(self):
        rec = post()
        rec["entries"].append({"number": LOST[0], "direction": LOST[1], "answer": "AB", "clue": "Now here (2)",
                               "enumeration": "2"})
        amended, _ = times_grids.amend(rec, {1: {"_unsourced": MARK}})
        self.assertEqual(amended["entries"], rec["entries"])


if __name__ == "__main__":
    unittest.main()
