import os
import unittest
from unittest import mock

import _path  # puts tools/ on sys.path
import edition_queue as eq
import plan_fork


class PerPaperPlanChild(unittest.TestCase):
    def test_off_outside_a_plan_child(self):
        with mock.patch.object(eq, "_PLAN_CHILD", [False]):
            self.assertFalse(eq.per_paper())
            self.assertEqual(eq.own_child("x", lambda: 7), 7)

    def test_off_by_env(self):
        with mock.patch.object(eq, "_PLAN_CHILD", [True]), mock.patch.dict(os.environ, {"CT_PLAN_PER_PAPER": "0"}):
            self.assertFalse(eq.per_paper())

    def test_own_child_answers_and_records_stats(self):
        with mock.patch.object(eq, "_PLAN_CHILD", [True]), mock.patch.object(eq, "_CHILD_STATS", []):
            self.assertEqual(eq.own_child("x", lambda: [1, 2]), [1, 2])
            self.assertEqual(eq._CHILD_STATS[0][0], "x")
            self.assertIn("peak", eq._CHILD_STATS[0][1])
            self.assertIn("plan child peak", eq.plan_stats(0.0))

    def test_own_child_error_comes_back(self):
        with mock.patch.object(eq, "_PLAN_CHILD", [True]):
            with self.assertRaises(ZeroDivisionError):
                eq.own_child("x", lambda: 1 / 0)

    def test_tree_ticks_counts_children(self):
        own = plan_fork.cpu_ticks(os.getpid())  # read first: ticks only grow, so one passing between the reads is no failure
        tree = plan_fork.tree_ticks(os.getpid())
        self.assertIsNotNone(tree)
        self.assertGreaterEqual(tree, own)


if __name__ == "__main__":
    unittest.main()
