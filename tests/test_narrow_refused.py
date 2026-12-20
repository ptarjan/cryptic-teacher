"""narrow_probe is true only for a cached probe strip whose clue column left_numbers finds with `near` alone; the reason is due for no empty row."""
import importlib.util
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "tools"))

spec = importlib.util.spec_from_file_location("narrow_refused", root / "tools" / "reasons" / "20261219_2359_narrow_refused.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# a probe strip 778 wide ending at the grid's left edge 1574: the grid 718 wide plus the 60 px pad
box = [796, 1000, 1574, 1700]


def column(x, n=10, height=25):
    return [[x, 1000 + 40 * i, x + 200, 1000 + 40 * i + height, f"{i + 1}. Clue words here"] for i in range(n)]


# numbers 0.5 of the grid's width left of it: nearer than the far span reaches, found with `near`
assert mod.narrow_probe({"box": box, "words": column(1574 - 360)}) is True
# the far column (0.8 of the width) is found by the far span: nothing narrow about it
assert mod.narrow_probe({"box": box, "words": column(1574 - 575)}) is False
# labels hugging the grid, too few numbered lines, no words: no column
assert mod.narrow_probe({"box": box, "words": [[1560, 1000 + 40 * i, 1572, 1025 + 40 * i, str(i + 1)] for i in range(10)]}) is False
assert mod.narrow_probe({"box": box, "words": column(1574 - 360, n=5)}) is False
assert mod.narrow_probe({"box": box, "words": []}) is False
# a strip cut by the page's left edge, or of no shape, measures nothing
assert mod.narrow_probe({"box": [0, 1000, 1574, 1700], "words": column(1574 - 360)}) is False
assert mod.narrow_probe({"words": column(1574 - 360)}) is False
assert mod.narrow_probe({"box": box, "words": [[1, 2, 3]]}) is False
assert mod.narrow_probe(None) is False
assert mod.REASON.text == mod.TEXT and mod.REASON.due is mod.due
assert mod.due(None) is False and mod.due({}) is False
print("ok")
