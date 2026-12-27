"""BLANK_EYE (blank_eye.seen_at): a model's clue is laid only where the readers' cached lines print it, line under line."""
import unittest

import _path  # puts tools/ on sys.path
import blank_eye

COL = (86, 0, 394, 400)


def lines(*texts):
    return [(100, 40 + 24 * i, 380, 60 + 24 * i, t) for i, t in enumerate(texts)]


class SeenAt(unittest.TestCase):
    def seen(self, body, *texts):
        return blank_eye.seen_at(lines(*texts), COL, 28, body, 24)

    def test_lines_under_one_another(self):
        self.assertTrue(self.seen("Wine my medi- cal adviser gives me", "28 Wine my medi-", "cal adviser gives", "me (5)"))

    def test_glued_to_the_next_column(self):
        glued = [(100, 40, 620, 60, "28 Wine my medi-1 The ways of the"), *lines("", "cal adviser gives me (5)")[1:]]
        self.assertTrue(blank_eye.seen_at(glued, COL, 28, "Wine my medi- cal adviser gives me", 24))

    def test_a_word_the_readers_print_otherwise(self):
        self.assertFalse(self.seen("Wine my medical adviser gave me", "28 Wine my medi-", "cal adviser gives", "me (5)"))

    def test_a_line_the_model_left_out(self):
        self.assertFalse(self.seen("Wine my medi- me", "28 Wine my medi-", "cal adviser gives", "me (5)"))
        self.assertFalse(self.seen("Wine my medi- cal adviser gives", "28 Wine my medi-", "cal adviser gives", "me today"))

    def test_a_clue_running_on_into_the_next_column(self):
        last = [(100, 300, 380, 320, "28 particular solvers")]
        self.assertTrue(blank_eye.seen_at(last, COL, 28, "particular solvers", 24))
        beside = [*last, (420, 40, 700, 60, "would tell me this")]
        self.assertFalse(blank_eye.seen_at(beside, COL, 28, "particular solvers", 24))

    def test_a_count_that_says_its_words(self):
        self.assertEqual(blank_eye.WORDS_COUNT.sub("(", "a quarrel (three words\u20142,\n1, 3)"), "a quarrel (2,\n1, 3)")
        self.assertEqual(blank_eye.WORDS_COUNT.sub("(", "(in two words)"), "(in two words)")

    def test_a_row_another_window_reads_further(self):
        short = [(100, 40, 300, 60, "28 He who is their master has"), (100, 64, 300, 84, "a great deal (4)")]
        full = (100, 40, 520, 60, "28 He who is their master has learned")
        body = "He who is their master has a great deal"
        self.assertTrue(blank_eye.seen_at(short, COL, 28, body, 24))
        self.assertFalse(blank_eye.seen_at(short, COL, 28, body, 24, [*short, full]))

    def test_a_row_glued_on_the_left_still_reads_further(self):
        glued = [(10, 40, 420, 60, "army that 28 The men to cover the retreat"), (100, 64, 300, 84, "are back (9)")]
        clean = (110, 40, 390, 60, "28 The men to cover the retreat")
        self.assertFalse(blank_eye.seen_at(glued, COL, 28, "The men to cover the are back", 24, [*glued, clean]))

    def test_marks_and_broken_words(self):
        rows = [(0, 0, 1, 1, "1 All mortals must at last"), (0, 0, 1, 1, "Oh! what a day")]
        self.assertEqual(blank_eye.unmarked("All! mortals must", rows), "All mortals must")
        self.assertEqual(blank_eye.unmarked("Oh! what a day", rows), "Oh! what a day")
        self.assertTrue(blank_eye.broken("Mis ogamists would not"))
        self.assertFalse(blank_eye.broken("There's no exhilarating air"))

    def test_as_printed(self):
        rows = [(0, 0, 9, 9, "1 Surtaxes that add to the"), (0, 0, 9, 9, "work-load? (5, 6)"), (0, 0, 9, 9, "a hand-")]
        self.assertEqual(blank_eye.as_printed("Surtaxes that add to the workload?", rows), "Surtaxes that add to the work-load?")
        self.assertEqual(blank_eye.as_printed("workload", [*rows, (0, 0, 9, 9, "my workload")]), "workload")
        self.assertEqual(blank_eye.as_printed('call it a " wandering voice "', rows), 'call it a "wandering voice"')
        self.assertEqual(blank_eye.as_printed('"Lo" and "behold"', rows), '"Lo" and "behold"')

    def test_another_number(self):
        self.assertFalse(self.seen("Old fur", "7 Old fur (7)"))

    def test_a_word_broken_at_a_line_end_is_closed_and_a_printed_hyphen_stays(self):
        join = lambda t, rows=(): blank_eye.LINE_BREAK.sub(lambda m: blank_eye.unbroken(m, rows), t)
        self.assertEqual(join("This little Ameri-can creature"), "This little American creature")
        self.assertEqual(join("Some turn-over", lines("4 Some turn-over, being")), "Some turn-over")

    def test_a_small_word_boxed_on_its_own_past_the_line_is_not_dropped(self):
        rows = [(100, 40, 250, 60, "31 European"), (264, 38, 284, 56, "or"), (120, 64, 210, 84, "Asiatic? (4)")]
        seen = lambda r: blank_eye.seen_at(r, (100, 0, 280, 500), 31, "European Asiatic?", 24)
        self.assertTrue(seen([rows[0], rows[2]]))
        self.assertIsNone(seen(rows))

    def test_a_clue_naming_a_light_the_puzzle_lacks_has_a_misread_figure(self):
        entries = {"2-down": {}, "21-across": {}}
        self.assertFalse(blank_eye.no_such_light("What 21 across sit on", entries))
        self.assertTrue(blank_eye.no_such_light("What 2, across sit on", entries))
        self.assertTrue(blank_eye.no_such_light("What 2 across sit on", entries))

    def test_a_stump_left_at_the_end_of_a_reading_is_not_dropped(self):
        rows = lambda end: [(100, 40, 320, 60, "26 The woman who would" + end), (120, 64, 250, 84, "mad-house (6)")]
        seen = lambda r: blank_eye.seen_at(r, (100, 0, 280, 500), 26, "The woman who would mad-house", 24)
        self.assertTrue(seen(rows("")))
        self.assertIsNone(seen(rows(" u")))

    def test_a_quotation_without_its_blank_lost_the_dash(self):
        self.assertTrue(blank_eye.blankless('"And his were gleaming" (Byron)'))
        self.assertFalse(blank_eye.blankless('"And his \u2014\u2014 were gleaming" (Byron)'))
        self.assertFalse(blank_eye.blankless('"Dearest egg" (anag.)'))


if __name__ == "__main__":
    unittest.main()
