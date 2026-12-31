"""tools/ordered_clues.py: clues with no numbers, in the conventional order, under a grid settled by its solution."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import note_entry
import ordered_clues

SAYS = "Solve the clues (which are normal and in the conventional order). No numbers need be shown."
LOOSE = "# ACROSS\n- One (3) (_2 words_)\n- Two (3)\n- Three (3)\n# DOWN\n- Four (3)\n- Five (3)\n- Six (3)\n"
ROWS = ["...", "...", "..."]


def note_of(path):
    return dict(line.split(": ", 1) for line in path.read_text().splitlines())


class Ordered(unittest.TestCase):
    def test_a_clues_place_in_its_list_is_its_light(self):
        text, why = ordered_clues.numbered(LOOSE, SAYS, ROWS)
        self.assertIsNone(why)
        self.assertEqual(text.splitlines(), ["A 1 One (3) (_2 words_)", "A 4 Two (3)", "A 5 Three (3)", "D 1 Four (3)", "D 2 Five (3)", "D 3 Six (3)"])

    def test_a_page_that_does_not_say_so_is_left_alone(self):
        for text, says in ((LOOSE, "Solve the clues, in the conventional order."), (LOOSE, "No numbers need be shown."),
                           ("- One (3)\n" + LOOSE, SAYS), (LOOSE.replace("- Two", "- [b] Two"), SAYS), (LOOSE.replace("DOWN", "OTHERS"), SAYS)):
            self.assertEqual(ordered_clues.numbered(text, says, ROWS), (None, None))

    def test_no_settled_grid_or_another_count_of_lights_is_refused(self):
        self.assertIn("settled grid", ordered_clues.numbered(LOOSE, SAYS, None)[1])
        self.assertIn("3 across clues in order", ordered_clues.numbered(LOOSE, SAYS, ["...", "###", "..."])[1])

    def test_the_folder_filed_holds_each_readers_own_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp, "typed")
            for name in ("a", "b"):
                (folder / name).mkdir(parents=True)
                (folder / name / "listener-1.loose").write_text(LOOSE.replace("One", name))
                (folder / name / "listener-1.note.txt").write_text(f"preamble: {SAYS}\n")
            into, refused = ordered_clues.readings(folder, {"listener-1": {"rows": ROWS}}, note_of, Path(tmp, "into"))
            self.assertEqual(refused, {})
            self.assertTrue((into / "b" / "listener-1.txt").read_text().startswith("A 1 b (3)"))
            self.assertTrue((into / "a" / "listener-1.note.txt").exists())
            self.assertFalse((into / "a" / "listener-1.loose").exists())
            into, refused = ordered_clues.readings(folder, {}, note_of, Path(tmp, "other"))
            self.assertEqual((into, list(refused)), (folder, ["listener-1"]))

    def test_the_notes_go_in_the_diagram_or_the_grid(self):
        for where in ("grid", "diagram"):
            self.assertTrue(note_entry.STATED.search(f"to harmonise the inconsistent notation and to enter the notes in the {where}"))


if __name__ == "__main__":
    unittest.main()
