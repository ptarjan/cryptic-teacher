#!/usr/bin/env python3
# Lights that run back and up from their numbers, and a page typed wrong is refused (back_lights, Listener 1914).
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import back_lights

SAID = ("The numbered clues relate to three two-letter words which become three-letter words when the diagram is completed. "
        "The rest are, however, alternately two and five in the order given. U is 'up', B 'back'.")
# 1U goes up the middle column, 1B and 2B back along row 3 and share the square of 1; the loose lights are four of two squares and four of five.
ROWS = ["b+rbb", "b+rbb", "bbbbb", "bbbbb", "bbbbb", "bbbbb", "....."]
NUMBERS = {(2, 2): 1, (2, 4): 2}
LOOSE = [{"clue": {"text": f"A clue {k}"}} for k in range(8)]


def page(rows=ROWS, numbers=NUMBERS, labels=("1B", "1U", "2B"), loose=LOOSE, said=SAID):
    """(the puzzle, why) of the page so typed."""
    return back_lights.puzzle_of({}, rows, [*({"label": lab, "clue": {"text": "A clue"}} for lab in labels), *loose], numbers, said)


def test_the_preamble():
    assert back_lights.said(SAID) and back_lights.said(SAID.replace("'", "\u2019"))
    for other in ("", None, SAID.replace("U is 'up'", "U is 'upper'"), SAID.replace("'back'", "'backwards'")):
        assert not back_lights.said(other)


def test_a_right_page():
    puzzle, why = page()
    assert why is None
    named = {e["label"]: [(c["y"], c["x"]) for c in e["cells"]] for e in puzzle["entries"] if "label" in e}
    assert named == {"1B": [(2, 2), (2, 1), (2, 0)], "1U": [(2, 2), (1, 2), (0, 2)], "2B": [(2, 4), (2, 3), (2, 2)]}
    assert sorted(e["length"] for e in puzzle["entries"] if e.get("unnumbered")) == [2] * 4 + [5] * 4
    assert len(puzzle["offGrid"]) == 8 and puzzle["squareLabels"][2] == ["", "", "1", "", "2"]
    assert not back_lights.faults(puzzle, ROWS)


def test_a_page_typed_wrong_is_refused():
    open_row = ["b+rbb", "b+rbb", "brbbb", *ROWS[3:]]    # a bar that stops 1B short
    for wrong in ({"rows": open_row}, {"rows": ROWS[:-1]}, {"numbers": {(2, 2): 1}}, {"numbers": {(2, 2): 1, (2, 3): 2}},
                  {"numbers": {(2, 2): 1, (2, 4): 3}}, {"labels": ("1B", "1U")}, {"labels": ("1B", "1U", "3B")}, {"labels": ("1B", "1U", "2A")},
                  {"labels": ("1B", "1B", "2B")}, {"loose": LOOSE[1:]}, {"loose": []}, {"said": SAID.replace("three-letter", "four-letter")},
                  {"said": SAID.replace("to three", "to four")}, {"said": SAID.replace("two and five", "two and six")},
                  {"said": "U is 'up', B 'back'."}):
        assert page(**wrong)[1], wrong


def test_a_filed_light_that_moved_is_a_fault():
    puzzle = page()[0]
    for change in (lambda p: p["entries"][0]["cells"].reverse(), lambda p: p["entries"][2]["position"].update(x=1),
                   lambda p: p["entries"].pop(), lambda p: p["squareLabels"][2].reverse(), lambda p: p["offGrid"].pop()):
        odd = copy.deepcopy(puzzle)
        change(odd)
        assert back_lights.faults(odd, ROWS)


if __name__ == "__main__":
    _calls.run(globals())
