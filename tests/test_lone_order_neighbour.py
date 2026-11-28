"""LONE_ORDER_NEIGHBOUR: Held.steady drops a filed number off both flanks by more than their own range, keeps a step."""
import datetime
import unittest

import _path  # puzzles tools/ on sys.path
import file_archive_org_puzzles as fa


def run(offsets, start=datetime.date(1984, 8, 1)):
    held = {}
    day = start
    for off in offsets:
        while day.weekday() == 6:
            day += datetime.timedelta(days=1)
        held[fa.telegraph_expected_number(day) + off] = day
        day += datetime.timedelta(days=1)
    return held


class LoneOrderNeighbour(unittest.TestCase):
    def steady(self, offsets):
        held = run(offsets)
        return held, fa.Held.of(held).steady(fa.telegraph_expected_number)

    def test_lone_spike_17_off_is_dropped(self):
        held, steady = self.steady([3, 3, 2, 3, 3, 3, -17, 3, 2, 3, 3, 3])
        self.assertEqual(len(held) - len(steady), 1)
        spike = [n for n, d in held.items() if n - fa.telegraph_expected_number(d) == -17]
        self.assertTrue(spike and spike[0] not in steady)

    def test_step_and_scatter_stay(self):
        held, steady = self.steady([3, 3, 2, 3, 4, 3, 3, 8, 8, 8, 9, 8])
        self.assertEqual(len(steady), len(held))
        held, steady = self.steady([3, 3, 1, 4, 2, 3, 5, 3, 2, 3, 3, 3])
        self.assertEqual(len(steady), len(held))

    def test_reason_registered(self):
        from fix_reasons import registered
        self.assertIn("20261128_2359_lone_order_neighbour", registered())


if __name__ == "__main__":
    unittest.main()
