"""BLANK_EYE (blank_eye.seen_at): a model's clue is laid only where the readers' cached lines print it, line under line."""
import unittest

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

    def test_another_number(self):
        self.assertFalse(self.seen("Old fur", "7 Old fur (7)"))


if __name__ == "__main__":
    unittest.main()
