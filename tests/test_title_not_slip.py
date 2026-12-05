"""placed(): a vouched title no filed puzzle holds that is no digit's slip of the date's count stands against it (and the
date-order checks refuse it), as times-1649's page, which prints No. 1,638 over the solution of 1,637, was filed as 1,649."""
import datetime
import unittest

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

D = datetime.date
HELD = fa.Held({1647: D(1935, 5, 24), 1650: D(1935, 5, 28)})
DAY = D(1935, 5, 27)


class DigitSlip(unittest.TestCase):
    def test_slips(self):
        self.assertTrue(fa.digit_slip(11999, 11909))
        self.assertTrue(fa.digit_slip(1638, 11638))
        self.assertFalse(fa.digit_slip(1638, 1649))
        self.assertFalse(fa.digit_slip(5205, 5075))


class TitleDay(unittest.TestCase):
    def test_neighbours_leave_one_day(self):
        self.assertEqual(fa.title_day(1648, HELD), D(1935, 5, 25))
        self.assertEqual(fa.title_day(1649, HELD), D(1935, 5, 27))

    def test_a_taken_day_or_a_missing_side_settles_nothing(self):
        self.assertIsNone(fa.title_day(1648, fa.Held({**HELD, 1646: D(1935, 5, 25)})))
        self.assertIsNone(fa.title_day(1651, HELD))
        self.assertIsNone(fa.title_day(1648, fa.Held({1647: D(1935, 5, 24), 1651: D(1935, 5, 28)})))


class Placed(unittest.TestCase):
    def test_count_is_the_unvouched_titles_number(self):
        self.assertEqual(fa.placed(1638, DAY, HELD, False), (1649, None))

    def test_vouched_title_far_off_the_count_is_refused(self):
        number, why = fa.placed(1638, DAY, HELD, True)
        self.assertIsNone(number)
        self.assertIn("out of date order", why)

    def test_vouched_title_one_off_the_count_still_stands_for_the_count_rules(self):
        self.assertEqual(fa.placed(1648, DAY, HELD, True), (1648, None))

    def test_vouched_one_digit_slip_keeps_the_count(self):
        self.assertEqual(fa.placed(1659, DAY, HELD, True), (1649, None))

    def test_title_filed_elsewhere_keeps_the_count(self):
        held = fa.Held({**HELD, 1638: D(1935, 5, 14)})
        self.assertEqual(fa.placed(1638, DAY, held, True), (1649, None))


if __name__ == "__main__":
    unittest.main()
