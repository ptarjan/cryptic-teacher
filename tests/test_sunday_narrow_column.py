"""left_numbers finds a narrow clue column (near=True) only where the far span finds none, the listed pages are 50, and the reason is due for none of an empty row."""
import importlib.util
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "tools"))
import file_archive_org_puzzles as fa

gbox = (1500, 1000, 2232, 1700)  # a grid 732 wide
# a column whose numbers stand 270 px left of the grid (0.37 of its width), 25 px print, ten numbered lines
narrow = [(1230, 1000 + 40 * i, 1470, 1025 + 40 * i, f"{i + 1}. Clue words here") for i in range(10)]
assert fa.left_numbers(narrow, gbox) is None
assert fa.left_numbers(narrow, gbox, near=True) == 1230
# the far column is found as before, and `near` does not move it
far = [(820, 1000 + 40 * i, 1000, 1025 + 40 * i, f"{i + 1}. Clue words") for i in range(10)]
assert fa.left_numbers(far, gbox) == 820
# labels hugging the grid (a figure within eight print heights of it) are no column
hug = [(1480, 1000 + 40 * i, 1495, 1025 + 40 * i, str(i + 1)) for i in range(10)]
assert fa.left_numbers(hug, gbox, near=True) is None
# too few numbered lines are no column
assert fa.left_numbers(narrow[:5], gbox, near=True) is None

spec = importlib.util.spec_from_file_location("sunday_narrow_column", root / "tools" / "reasons" / "20261219_2359_sunday_narrow_column.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
ids = mod.ids()
assert len(ids) == 50 and all(re.fullmatch(r"sundaytimes-\d+", i) for i in ids), ids
assert mod.REASON.text == mod.TEXT and mod.REASON.due is mod.due
assert mod.due(None) is False and mod.due({}) is False
print("ok")
