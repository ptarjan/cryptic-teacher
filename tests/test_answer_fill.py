#!/usr/bin/env python3
# Does tools/answer_fill.py find every way a list of answers fills a grid?
#
#     python3 tests/test_answer_fill.py
#
# file_answer_lists files a puzzle on there being one way only, so a way it
# misses publishes a wrong puzzle. Fixtures are hand-built.
import sys
from itertools import permutations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import answer_fill

# Across lights of 5, 5 and 3, downs of 5 and 5.
GRID = (".....", ".###.", ".....", ".###.", "...#.")
WORDS = ["AXFYK", "EZJWQ", "ABCDE", "FGHIJ", "KLM"]
TRUE = {(1, "across"): 2, (1, "down"): 0, (2, "down"): 1, (3, "across"): 3, (4, "across"): 4}
# Its own transpose: three fives each way.
SQUARE = (".....", ".#.#.", ".....", ".#.#.", ".....")


def slowly(grid, words):
    """Every fill, by trying every order."""
    sh = answer_fill.shape(grid)
    out = []
    for order in permutations(range(len(words))):
        at = {}
        if all(len(words[j]) == len(run) for j, run in zip(order, sh.cells)) and all(
                at.setdefault(c, ch) == ch for j, run in zip(order, sh.cells) for c, ch in zip(run, words[j])):
            out.append(dict(zip(sh.lights, order)))
    return out


def same(a, b):
    key = lambda f: sorted(f.items())
    return sorted(map(key, a)) == sorted(map(key, b))


def test_one_way():
    assert answer_fill.fills(GRID, WORDS) == [TRUE]
    assert answer_fill.fills(GRID, WORDS[:-1] + ["XLM"]) == [], "a wrong letter at a crossing"
    assert answer_fill.fills(GRID, WORDS[:-1]) == [], "an answer short"
    assert answer_fill.fills(GRID, WORDS + ["NOP"]) == [], "an answer over"


def test_every_way():
    # A square's answers read either way round; so do two that swap places.
    plain = ["ABCDE", "FGHIJ", "KLMNO", "AXFYK", "CPHQM", "EZJWO"]
    got = answer_fill.fills(SQUARE, plain, limit=9)
    assert len(got) == 2 and same(got, slowly(SQUARE, plain)), got
    swap = ["ABCDE", "FGHIJ", "KLMNO", "AXFYK", "CPHQM", "EZJWO"]
    swap[4] = "CXHYM"
    alike = ["AAAAA", "AAAAA", "AAAAA", "ABACA", "ADAEA", "AFAGA"]
    for words in (swap, alike):
        got = answer_fill.fills(SQUARE, words, limit=999)
        assert same(got, slowly(SQUARE, words)), len(got)
    assert len(answer_fill.fills(SQUARE, alike, limit=3)) == 3
    assert answer_fill.fills(SQUARE, alike, limit=999, max_nodes=5) is None, "ran out"


def test_transpose():
    turned = answer_fill.transpose(GRID)
    assert answer_fill.transpose(turned) == GRID and turned != GRID
    (fill,) = answer_fill.fills(turned, WORDS)
    assert fill[1, "down"] == WORDS.index("ABCDE"), fill
    assert answer_fill.transpose(SQUARE) == SQUARE


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
