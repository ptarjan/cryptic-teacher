import os
import unittest
from unittest import mock

import _path  # puts tools/ on sys.path
import edition_queue as eq
import file_archive_org_puzzles as fa


class PlanChildShedsPaperMemos(unittest.TestCase):
    def setUp(self):
        self.plans = dict(fa._PAPER_PLANS)
        self.planned = dict(fa._PLANNED)
        self.addCleanup(self._restore)

    def _restore(self):
        fa._PAPER_PLANS.clear()
        fa._PAPER_PLANS.update(self.plans)
        fa._PLANNED.clear()
        fa._PLANNED.update(self.planned)

    def fill(self):
        fa._PAPER_PLANS[("c", "times", "l")] = fa.PaperPlan((None, None))
        fa._PLANNED[("c", "times", "l")] = ("stamp", 0.0, ([], []), None)

    def test_the_plan_child_drops_them_after_a_paper(self):
        self.fill()
        with mock.patch.object(eq, "_PLAN_CHILD", [True]):
            eq.shed_words()
        self.assertEqual(fa._PAPER_PLANS, {})
        self.assertEqual(fa._PLANNED, {})

    def test_the_queue_parent_keeps_them_for_its_next_plan(self):
        self.fill()
        with mock.patch.object(eq, "_PLAN_CHILD", [False]):
            eq.shed_words()
        self.assertEqual(len(fa._PAPER_PLANS), 1)
        self.assertEqual(len(fa._PLANNED), 1)

    def test_off_by_the_environment(self):
        self.fill()
        with mock.patch.object(eq, "_PLAN_CHILD", [True]), mock.patch.dict(os.environ, {"CT_PLAN_SHED": "0"}):
            eq.shed_words()
        self.assertEqual(len(fa._PAPER_PLANS), 1)


if __name__ == "__main__":
    unittest.main()
