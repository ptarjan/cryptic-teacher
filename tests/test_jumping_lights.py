#!/usr/bin/env python3
# Down lights that jump between listed rows and across lights that run on from row to row, and a page typed wrong is refused (jumping_lights).
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import jumping_lights

SAID = ("Down lights appear in jumping-cracker form. The first line of each couplet contains three clues; the second hides jumbles of their "
        "answers. The four unclued across lights tell of a display.")
ROWS = ["r..", "...", ".r.", "...", "...", "..."]
EDGES = {"left": {"labels": [*"123456"]}, "bottom": {"labels": ["i", "", "ii"]}}
FRAME = {"right": [2, 5]}
TYPED = """[i] 3, 1 (2) 6, 2 (2) 5, 4 (2)
Three clues in a row\u2014
And a jumble below.
[ii] 1, 6 (2) 2, 5 (2) 4, 3 (2)
Three more of a kind,
And their jumble behind."""


def page():
    return jumping_lights.couplets(TYPED)[0]


def filed():
    puzzle, why = jumping_lights.puzzle_of({"id": "listener-1"}, ROWS, FRAME, EDGES, page(), SAID)
    assert why is None, why
    return {**puzzle, "preamble": SAID}


def test_the_preamble():
    assert jumping_lights.said(SAID) == 4
    assert jumping_lights.said(SAID.replace("jumping-cracker", "the usual")) is None and jumping_lights.said(None) is None


def test_a_right_page_files():
    puzzle = filed()
    squares = lambda light: [(c["x"], c["y"]) for c in light["cells"]]
    assert [squares(e) for e in puzzle["entries"][:2]] == [[(0, 2), (0, 0)], [(0, 5), (0, 1)]]
    assert puzzle["entries"][0]["label"] == "i 3, 1 (2)" and puzzle["entries"][5]["clue"] == {"lines": [3]}
    assert [len(light["cells"]) for light in puzzle["unclued"]] == [5, 2, 7, 4]
    assert squares(puzzle["unclued"][3]) == [(0, 5), (1, 5), (2, 5), (0, 0)]    # from the last row round to the first
    assert puzzle["offGrid"][2]["lights"] == [["4-down"], ["5-down"], ["6-down"]] and puzzle["offGrid"][3]["noAnswer"]
    assert not jumping_lights.faults(puzzle, ROWS)


def test_a_wrong_page_is_refused():
    lists = lambda old, new: jumping_lights.couplets(TYPED.replace(old, new))[0]
    assert TYPED.count("3, 1 (2)") == TYPED.count("[ii]") == 1
    for why, bad in {
            "every row once": (ROWS, FRAME, EDGES, lists("3, 1 (2)", "3, 2 (2)"), SAID),
            "does not name its 3 rows": (ROWS, FRAME, EDGES, lists("3, 1 (2)", "3, 1 (3)"), SAID),
            "not three lists": (ROWS, FRAME, EDGES, lists("3, 1 (2) ", ""), SAID),
            "not labelled as the columns": (ROWS, FRAME, EDGES, lists("[ii]", "[iii]"), SAID),
            "left edge does not number": (ROWS, FRAME, {**EDGES, "left": {"labels": [*"123465"]}}, page(), SAID),
            "the preamble counts 5": (ROWS, FRAME, EDGES, page(), SAID.replace("four", "five")),
            "the bars cut 2": (ROWS, None, EDGES, page(), SAID),
            "the bars cut 3": (ROWS, {"right": [2]}, EDGES, page(), SAID),
            "more than bars at the right": (["b..", *ROWS[1:]], FRAME, EDGES, page(), SAID)}.items():
        assert why in (jumping_lights.puzzle_of({}, *bad)[1] or ""), why
    for frame in ({"right": [5, 2]}, {"right": [2, 2, 5]}, {"right": [2, 7]}, {"right": [0, 2]}, {**FRAME, "left": [1]}):
        assert "bars on the frame" in (jumping_lights.puzzle_of({}, ROWS, frame, EDGES, page(), SAID)[1] or ""), frame


def test_a_filed_puzzle_is_held_to_its_page():
    def hurt(change, rows=ROWS):
        puzzle = copy.deepcopy(filed())
        change(puzzle)
        return jumping_lights.faults(puzzle, rows)
    assert hurt(lambda p: p["entries"][0]["cells"].reverse())
    assert hurt(lambda p: p["entries"][0].update(label="i 1, 3 (2)"))
    assert hurt(lambda p: p["entries"].pop())
    assert hurt(lambda p: p["unclued"].pop())
    assert hurt(lambda p: p["unclued"][0]["cells"].pop())
    assert hurt(lambda p: p.pop("frameBars"))
    assert hurt(lambda p: p["offGrid"][0].update(answers=2))
    assert hurt(lambda p: p["offGrid"][1].pop("noAnswer"))
    assert hurt(lambda p: None, ["...", *ROWS[1:]])
    assert hurt(lambda p: p.update(preamble="A plain page."))    # its frame bars are then no one's
    assert not jumping_lights.faults({"preamble": "A plain page."}, ROWS)


def test_two_readers():
    cut = jumping_lights.couplets(TYPED.replace("in a row", "in\na row"))[0]    # one types the verse by its printed lines
    assert jumping_lights.agreed({"a": page(), "b": page()}) == (page_of(page()), None)
    assert jumping_lights.agreed({"a": page(), "b": cut, "look 1": page()}) == (page_of(page()), None)
    other = jumping_lights.couplets(TYPED.replace("jumble below", "tumble below"))[0]
    assert "types the lists or the words" in jumping_lights.agreed({"a": page(), "b": other})[1]
    assert "two readers" in jumping_lights.agreed({"a": page(), "look 1": page()})[1]
    assert "no two lines" in jumping_lights.agreed({"a": page(), "b": cut})[1]
    moved = jumping_lights.couplets(TYPED.replace("row\u2014\nAnd a", "row\u2014And\na"))[0]
    assert "no two lines" in jumping_lights.agreed({"a": page(), "b": page(), "c": moved, "d": moved})[1]
    assert jumping_lights.couplets("3, 1 (2)\nNo label")[1]


def page_of(couplets):
    return [(label, lists, tuple(verse)) for label, lists, verse in couplets]


if __name__ == "__main__":
    _calls.run(globals())
