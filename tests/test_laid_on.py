import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ft_puzzles
import groups
import parse_bigdave44
import times_grids as tg

GRID = [".....", ".#.#.", ".....", ".#.#.", "....."]
WORDS = {(1, "across"): "ABCDE", (1, "down"): "APFQK", (2, "down"): "CRHSM", (3, "down"): "ETJUO",
         (4, "across"): "FGHIJ", (5, "across"): "KLMNO"}


def entry(number, way, answer, clue="A clue (5)"):
    return {"number": number, "direction": way, "answer": answer, "clue": clue, "enumeration": "5"}


def record(entries, **more):
    return {"post_id": 1, "series": "toughie", "entries": entries, **more}


class LaidOn(unittest.TestCase):
    def setUp(self):
        self.whole = [entry(n, d, w) for (n, d), w in WORDS.items()]

    def named(self, rec):
        return {(e["number"], e["direction"]): e["answer"] for e in rec["entries"]}

    def test_the_words_make_the_grid(self):
        self.assertTrue(tg.answers_fit(GRID, record(self.whole)))

    def test_a_light_given_the_other_direction(self):
        slipped = [e if (e["number"], e["direction"]) != (4, "across") else dict(e, direction="down") for e in self.whole]
        self.assertEqual(self.named(tg.laid_on(record(slipped), GRID)), WORDS)

    def test_a_linked_answer_headed_by_its_first_light_alone(self):
        kept = [e for e in self.whole if e["number"] != 4 and (e["number"], e["direction"]) != (5, "across")]
        rec = tg.laid_on(record([*kept, entry(4, "across", "FGHIJKLMNO", "& 5 Two words (10)")]), GRID)
        self.assertEqual(self.named(rec), WORDS)
        clues = {(e["number"], e["direction"]): e["clue"] for e in rec["entries"]}
        self.assertEqual((clues[4, "across"], clues[5, "across"]), ("Two words (10)", "See 4"))

    def test_a_linked_answer_of_an_ft_post_runs_into_a_light_it_clues_too(self):
        row = '<tr><td>{}</td><td><span>{}</span></td><td>{}</td></tr>'
        rows = row.format("4, 5", "FGHIJ KLMNO", "Two words (5,5)") + row.format("5", "KLMNO", "See 4 (5)")
        entries, unsplit = ft_puzzles.parse_entries(f"<table><tr><td>ACROSS</td></tr>{rows}</table>")
        self.assertEqual([(e["number"], e["answer"]) for e in entries], [(5, "KLMNO")])
        kept = [e for e in self.whole if e["number"] not in (4, 5)]
        self.assertEqual(self.named(tg.split_by(record([*kept, *entries], unsplit=unsplit), GRID)), WORDS)

    def test_a_light_leads_one_linked_answer_and_continues_another_whose_heading_names_it(self):
        kept = [e for e in self.whole if (e["number"], e["direction"]) not in ((1, "across"), (4, "across"), (5, "across"))]
        four = {"lights": [[4, "across"], [5, None]], "answer": "FGHIJKLMNO", "clue": "Two words (10)"}
        one = {"lights": [[1, "across"], [4, None]], "answer": "ABCDEFGHIJ", "clue": "Two more (10)"}
        rec = tg.laid_on(record(kept, unsplit=[four, one]), GRID)
        self.assertEqual(self.named(rec), WORDS)
        self.assertEqual({e["number"]: e["clue"] for e in rec["entries"] if e["direction"] == "across"},
                         {1: "Two more (10)", 4: "Two words (10)", 5: "See 4"})
        unnamed = entry(1, "across", "ABCDEFGHIJ", "Two more (10)")
        self.assertIsNone(tg.laid_on(record([*kept, unnamed], unsplit=[four]), GRID))

    def test_an_answer_headed_by_its_second_light_starts_in_the_unnamed_one_before(self):
        kept = [e for e in self.whole if e["number"] not in (4, 5)]
        rec = tg.laid_on(record([*kept, entry(5, "across", "FGHIJKLMNO", "Two words (10)")]), GRID)
        self.assertEqual(self.named(rec), WORDS)
        self.assertIsNone(tg.laid_on(record([*kept, entry(4, "across", "KLMNOFGHIJ", "Two words (10)")]), GRID))

    def test_lights_of_a_linked_answer_grouped_in_the_order_they_read(self):
        ids = ["8-down", "22-across", "20-across"]
        by_id = {i: {"clue": "See 8"} for i in ids}
        by_id["8-down"]["clue"] = "Band (5,3,3,10)"
        found = {i: ["8-down", "20-across", "22-across"] for i in ids}
        groups.share_lights(found, {"8-down": ids}, by_id)
        self.assertEqual(found, dict.fromkeys(ids, ids))

    def test_a_linked_answer_corrected_whole_is_split_as_corrected(self):
        kept = [e for e in self.whole if e["number"] not in (4, 5)]
        slip = {"lights": [[4, "across"], [5, None]], "answer": "FGHIJKLMN", "clue": "Two words (10)"}
        rec = record(kept, unsplit=[slip])
        amended, made = tg.amend(rec, {1: {(4, "across"): "FGHIJKLMNO"}})
        self.assertEqual(self.named(tg.split_by(amended, GRID)), WORDS)
        row = {"corrections": made}
        split = tg.split_by(tg.answered_groups(rec, row), GRID)
        self.assertEqual({(e["number"], e["direction"]): e["answer"] for e in tg.answers(split, row)}, WORDS)

    def test_a_light_no_answer_reaches(self):
        self.assertIsNone(tg.laid_on(record(self.whole[:-1]), GRID))

    def test_a_crossing_that_disagrees(self):
        wrong = [e if e["answer"] != "CRHSM" else dict(e, answer="CRXSM") for e in self.whole]
        self.assertIsNone(tg.laid_on(record(wrong), GRID))

    def test_a_clue_that_opens_with_its_own_reference_keeps_it(self):
        run = [(5, "across"), (10, "across")]
        self.assertEqual(tg.without_head("10a Dance movement", run), "Dance movement")
        self.assertEqual(tg.without_head("5 gold rings", run), "5 gold rings")
        self.assertEqual(tg.without_head("1ac? Ordinary grub", run), "1ac? Ordinary grub")


class ReadByEye(unittest.TestCase):
    def test_a_light_added_replaced_and_dropped(self):
        rec = record([entry(1, "across", "WRONG"), entry(9, "across", "MADEUP")],
                     unsplit=[{"lights": [[2, "down"], [1, "across"]], "answer": "X"}])
        table = {"1": {"_": "why", "1 across": ["RIGHT", "5", "Clue (5)"], "2 down": ["ADDED", None, "See 1"], "9 across": None}}
        read = parse_bigdave44.tftt.read_by_eye(rec, table)
        self.assertEqual([(e["number"], e["direction"], e["answer"]) for e in read["entries"]],
                         [(1, "across", "RIGHT"), (2, "down", "ADDED")])
        self.assertNotIn("unsplit", read)


if __name__ == "__main__":
    unittest.main()
