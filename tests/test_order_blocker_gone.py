"""ORDER_BLOCKER_GONE: a write refused for a filed neighbour's date is due again once that neighbour is no longer filed so."""
import importlib.util
import unittest
from pathlib import Path

import _path  # noqa: F401  (puzzles tools/ on sys.path)

PATH = Path(__file__).resolve().parent.parent / "tools" / "reasons" / "20261128_2359_order_blocker_gone.py"
spec = importlib.util.spec_from_file_location("order_blocker_gone", PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

WHY = "refusing to write independent-3523: DATE dated 1998-02-02, not after independent-3522's 1998-03-07"
ROW = {"edition": "GaleIndependent1998UKEnglish/1998-02-02", "verdicts": [{"number": 3523, "refusedWrite": WHY}]}


class OrderBlockerGone(unittest.TestCase):
    def test_named(self):
        self.assertEqual(mod.blockers(ROW), [("independent", 3522, "1998-03-07")])
        self.assertEqual(mod.blockers({"verdicts": [{"refusedWrite": "SHAPE x"}]}), [])

    def test_gone_when_renamed_or_redated(self):
        named = mod.blockers(ROW)
        self.assertFalse(mod.gone(named, {3522: "1998-03-07"}, "independent"))
        self.assertTrue(mod.gone(named, {3552: "1998-03-07"}, "independent"))
        self.assertTrue(mod.gone(named, {3522: "1998-01-31"}, "independent"))
        self.assertFalse(mod.gone(named, {3552: "1998-03-07"}, "telegraph"))

    def test_registered(self):
        from fix_reasons import registered
        self.assertIn("20261128_2359_order_blocker_gone", registered())


if __name__ == "__main__":
    unittest.main()
