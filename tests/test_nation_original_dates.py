"""fetch_nation.meta dates a Lewis reprint by the issue its page names:
258 says "...and appeared in the April 10, 1948, issue" (not "originally"),
and 259 prints December 24, 1955 between 1948's April 10 and May 1, which
SOURCE_DATE_WRONG moves to April 24, 1948."""
import unittest

import _path  # puts tools/ on sys.path
import fetch_nation as fn


def page(number, sentence):
    return (f'<meta property="og:title" content="Puzzle No. {number}">'
            f'<p>{sentence}</p>')


class OriginalDates(unittest.TestCase):
    def test_and_appeared_in_names_the_original(self):
        m = fn.meta(page(258, "This was Frank's twenty-sixth puzzle for The Nation "
                              "and appeared in the April 10, 1948, issue."))
        self.assertEqual((m["date"], m["original"]), ("1948-04-10", True))

    def test_originally_appeared_in_still_names_it(self):
        m = fn.meta(page(260, "This puzzle originally appeared in the May 1, 1948, issue."))
        self.assertEqual((m["date"], m["original"]), ("1948-05-01", True))

    def test_259_is_moved_off_its_misprinted_1955(self):
        m = fn.meta(page(259, "This puzzle originally appeared in the December 24, 1955, issue."))
        self.assertEqual(m["date"], "1948-04-24")


if __name__ == "__main__":
    unittest.main()
