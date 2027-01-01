#!/usr/bin/env python3
# Word squares whose corners overlap: the lights are laid across the bars that cut them, and a page typed wrong is refused (word_squares).
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import word_squares

NINE = ("The diagram provides for nine word-squares, four of four-letter words, four of five-letter words, and one of six-letter words. One "
        "corner of each of the five-letter word-squares overlaps one corner of the six-letter word-square. The serial numbers of the clues are "
        "the numbers at the left-hand end of the respective words in the diagram.")


def test_the_preamble():
    words, outer, inner = word_squares.said(NINE)
    assert (dict(words), outer, inner) == ({4: 16, 5: 20, 6: 6}, 5, 6)
    assert not word_squares.said(NINE.replace("overlaps one corner", "touches one side"))
    assert not word_squares.said(NINE.replace("serial numbers", "names"))


def page():
    """Nine squares as Listener 1068 has them: fours in the middle of each side, fives on the corners of a six."""
    corners = [(0, 5, 4), (0, 0, 5), (0, 9, 5), (4, 4, 6), (5, 0, 4), (5, 10, 4), (9, 0, 5), (9, 9, 5), (10, 5, 4)]
    left = sorted((y + i, x, n) for y, x, n in corners for i in range(n))
    numbers = {(y, x): k for k, (y, x, _) in enumerate(left, 1)}
    words = {4: "FOUR", 5: "FIVE", 6: "SIX"}
    lines = []
    for n in words:
        for k, (_, _, size) in enumerate(left, 1):
            if size == n:
                head = {} if lines and lines[-1]["size"] == n else {"heading": f"{words[n]}-LETTER WORD-SQUARES"}
                lines.append({**head, "size": n, "label": f"[({k})]", "clue": {"text": "34."}})
    lines = [{k: v for k, v in line.items() if k != "size"} for line in lines]
    return word_squares.outlines([(x, y, n, []) for y, x, n in corners], ["." * 14] * 14), numbers, lines


def test_a_right_page_files_and_a_wrong_one_is_refused():
    rows, numbers, lines = page()
    puzzle, why = word_squares.puzzle_of({}, rows, numbers, lines, NINE)
    assert why is None and len(puzzle["entries"]) == 84 and all(line["bothWays"] for line in puzzle["offGrid"])
    puzzle["preamble"] = NINE
    assert not word_squares.faults(puzzle, rows)
    lost = [*rows[:3], rows[3].replace("b", ".", 1), *rows[4:]]
    moved = {**{k: n for k, n in numbers.items() if n != 5}, (1, 6): 5}
    swapped = {**numbers, (0, 0): 2, (0, 5): 1}
    fewer = [{**line, **({"heading": "FIVE-LETTER WORD-SQUARES"} if "SIX" in line.get("heading", "") else {})} for line in lines]
    for bad in ((lost, numbers, lines), (rows, moved, lines), (rows, swapped, lines), (rows, numbers, lines[:-1]), (rows, numbers, fewer)):
        assert word_squares.puzzle_of({}, *bad, NINE)[1]
    assert word_squares.puzzle_of({}, rows, numbers, [{k: v for k, v in lines[0].items() if k != "heading"}, *lines[1:]], NINE)[1]
    for k, v in (("length", 3), ("number", 99), ("position", {"x": 1, "y": 1})):
        odd = copy.deepcopy(puzzle)
        odd["entries"][0][k] = v
        assert word_squares.faults(odd, rows), k
    assert word_squares.faults(puzzle, lost)


if __name__ == "__main__":
    _calls.run(globals())
