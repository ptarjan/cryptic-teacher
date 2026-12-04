#!/usr/bin/env python3
# A bounded page build (build_seo_pages.py --render-limit, the push's) renders
# what must be rendered and the newest up to its limit, and carries the rest.
# Run: python3 tests/test_page_budget.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import build_seo_pages as b  # noqa: E402

ids = [f"p{n}" for n in range(10)]            # newest first
missed = list(range(10))
adoptable = {i: f"k{i}" for i in range(10) if i not in (4, 7)}   # 4 and 7 have no page on disk

render, carry = b.budget_split(missed, ids, adoptable, {"p9"}, 5)
assert render == [0, 1, 4, 7, 9], render        # no page on disk, a first id, then the newest to the limit
assert carry == [2, 3, 5, 6, 8], carry
assert sorted(render + carry) == missed

render, carry = b.budget_split(missed, ids, adoptable, set(), 0)
assert render == [4, 7] and len(carry) == 8, (render, carry)   # a new page is never carried

render, carry = b.budget_split(missed, ids, adoptable, set(), 100)
assert render == missed and carry == [], "a limit above the misses renders them all"

assert b.option(["x", "--render-limit", "5"], "--render-limit") == "5"
assert b.option(["x"], "--render-limit") is None
print("ok: the bounded page build")
