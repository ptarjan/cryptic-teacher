"""trove_solution_ocr.framings() kept by its picture (framing_memo): the same answer as unmemoised, a copy each call,
the caller's own picture where the answer holds the picture (aligned_framings tells it by `is`), and no call twice."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
try:
    import numpy as np
except ImportError:
    print("skip: no numpy")
    sys.exit(0)
import framing_memo

calls = []


def framings(gray, grid):
    calls.append(1)
    if not gray.any():
        raise ValueError("no ink in the image")
    patch = gray[1:] + 0
    return [(patch, np.array([0, 1, 2]), np.array([0, 1, 2])), (gray, np.array([3.5, 4.5]), [1, 2])]


import collections
kept = collections.OrderedDict()
memo = framing_memo.memoised(framings, kept)
grid = ["..", ".."]
gray = np.arange(12, dtype=np.uint8).reshape(3, 4)
first = memo(gray, grid)
want = framings(gray, grid)
calls.clear()
again = memo(gray.copy(), grid)
assert calls == [], "a picture of the same pixels was read again"
for (g1, y1, x1), (g2, y2, x2) in zip(want, again):
    assert np.array_equal(g1, g2) and np.array_equal(y1, y2) and np.array_equal(x1, x2)
    assert type(y1) is type(y2) and type(x1) is type(x2)
other = gray.copy()
again = memo(other, grid)
assert again[1][0] is other and again[0][0] is not other, "the picture's own framing is the caller's picture"
again[0][0][0, 0] = 99
again[0][1][0] = 99
assert np.array_equal(memo(gray, grid)[0][0], want[0][0]) and memo(gray, grid)[0][1][0] == 0, "a caller's change reached the kept answer"
calls.clear()
memo(gray, ["...", "...", "..."])
assert calls == [1], "another grid is another answer"
memo(gray + 1, grid)
assert calls == [1, 1], "other pixels are another answer"
for bad in (np.zeros((3, 4), dtype=np.uint8),) * 2:
    try:
        memo(bad, grid)
        raise AssertionError("no ink did not raise")
    except ValueError:
        pass
assert len(calls) == 4, "a refusal is not kept: it is asked again"
for k in range(framing_memo.KEEP + 3):
    memo(gray + 2 + k, grid)
assert len(kept) <= framing_memo.KEEP

# read_lattice: kept by every input, a copy each call
lcalls = []


def read_lattice(g, ys, xs, grid, blocks=None):
    lcalls.append(1)
    return {("1", "across"): "AB"}, {"blocks": blocks}, {(0, 0): "A"}, {("1", "across"): {"AB"}}


lat = framing_memo.memoised_lattice(read_lattice, collections.OrderedDict())
first = lat(gray, [0, 1], [0, 1], grid, 0.9)
again = lat(gray.copy(), [0, 1], [0, 1], grid, 0.9)
assert lcalls == [1] and again == first and again is not first
again[3][("1", "across")].add("CD")
assert lat(gray, [0, 1], [0, 1], grid, 0.9)[3][("1", "across")] == {"AB"}, "a caller's change reached the kept answer"
lat(gray, [0, 1], [0, 1], grid, 0.8)
lat(gray, [0, 2], [0, 1], grid, 0.9)
lat(gray, [0.0, 1.0], [0, 1], grid, 0.9)
lat(gray + 1, [0, 1], [0, 1], grid, 0.9)
assert len(lcalls) == 5, "every input is part of the key"
print("ok")
