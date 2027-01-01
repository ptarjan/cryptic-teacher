#!/usr/bin/env python3
# Lights clued by the underlined portions of a printed passage, one running on into the next row, and a page typed wrong is refused (passage_lights).
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import jumping_lights
import page_puzzle
import passage_lights

SAID = ("Solvers will see that portions of the passage have been underlined by Kidd, and these are anagrams of the words which comprise "
        "the message. The words appear in the passage in diagram order.")
ROWS = ["#.r..", "..r..", "....#"]
NUMBERS = {(0, 1): 1, (0, 3): 2, (1, 3): 3, (2, 0): 4}
FRAME = {"right": [2]}
LINES = ["5<u>;8</u>46<u>(3\u2605</u>", "<u>4);</u>9<u>;)</u><u>1234</u>0"]    # the second portion runs over the line's end


def made(lines=LINES, note=None, rows=ROWS, frame=FRAME, numbers=NUMBERS):
    return passage_lights.puzzle_of({"dimensions": {"cols": 5, "rows": 3}, "unclued": []}, rows, frame, numbers, lines, SAID, note)


def test_lights_and_their_portions():
    puzzle, why = made(["5<u>;8</u>46<u>(3</u>", "<u>4);</u>9<u>;)</u><u>1234</u>0"])
    assert not why, why
    assert [(e["number"], e["clue"]["text"], e["length"]) for e in puzzle["entries"]] == [(1, ";8", 2), (2, "(34);", 5), (3, ";)", 2), (4, "1234", 4)]
    assert [e["clue"].get("asPrinted") for e in puzzle["entries"]] == [None, None, [";)"], None]    # a bracket with no pair
    assert puzzle["entries"][1]["cells"] == [{"x": 3, "y": 0}, {"x": 4, "y": 0}, {"x": 0, "y": 1}, {"x": 1, "y": 1}, {"x": 2, "y": 1}]
    assert [n for n, e in enumerate(puzzle["entries"], 1) if "cells" in e] == [2]
    assert puzzle["squareLabels"][0] == ["", "1", "", "2", ""] and puzzle["frameBars"] == FRAME and "unclued" not in puzzle
    assert puzzle["passage"][0] == {"text": "5;846(3", "underlined": [{"at": 1, "length": 2}, {"at": 5, "length": 2}]}
    assert passage_lights.marked(puzzle["passage"][0]) == "5<u>;8</u>46<u>(3</u>"
    assert "5<u>;8</u>46<u>(3</u><br><u>4);</u>9" in page_puzzle.passage(puzzle)[0] and page_puzzle.passage({}) == []
    assert not passage_lights.faults(puzzle, ROWS)


def test_a_portion_of_another_length_is_named_in_our_note():
    assert "2: '(3\u26054);' has 6 signs and its light 5 squares" in made()[1]
    note = "The paper underlines six signs for 2, \u201c(3\u26054);\u201d, whose light has five squares."
    puzzle, why = made(note=note)
    assert not why, why
    assert passage_lights.faults(puzzle, ROWS)    # without the note on it
    assert not passage_lights.faults({**puzzle, "paperErrorNote": note}, ROWS)
    for other in (note.replace("for 2", "for 12"), note.replace("for 2", "for 3"), note.replace("(3", "(4"), "The paper underlines 2 wrongly."):
        assert made(note=other)[1], other


def test_a_page_typed_wrong_is_refused():
    good = ["5<u>;8</u>46<u>(3</u>", "<u>4);</u>9<u>;)</u><u>1234</u>0"]
    assert "3 portions" in made(["<u>;8</u>0", "<u>(34);</u><u>;)</u>1234"])[1]
    assert "an underline alone" in made([good[0], "<u>4);9<u>;)</u><u>1234</u>0"])[1]
    assert "row 3, column 1: the bars start no light there and the page prints 4" in made(good, frame=None)[1]
    assert "the page prints no number" in made(good, numbers={k: n for k, n in NUMBERS.items() if n != 3})[1]
    assert "more than black squares" in made(good, rows=["#.b..", *ROWS[1:]])[1]
    for frame in ({"right": [4]}, {"right": [2, 2]}, {"right": [2], "left": [1]}):
        assert "bars on the frame" in made(good, frame=frame)[1], frame


def test_a_filed_puzzle_is_held_to_its_page():
    filed = made(["5<u>;8</u>46<u>(3</u>", "<u>4);</u>9<u>;)</u><u>1234</u>0"])[0]

    def hurt(change):
        puzzle = copy.deepcopy(filed)
        change(puzzle)
        return passage_lights.faults(puzzle, ROWS)
    assert hurt(lambda p: p["entries"].pop())
    assert hurt(lambda p: p["entries"][0]["clue"].update(text="8;"))
    assert hurt(lambda p: p["entries"][2]["clue"].pop("asPrinted"))
    assert hurt(lambda p: p["entries"][1].pop("cells"))
    assert hurt(lambda p: p.pop("passage"))
    assert hurt(lambda p: p["passage"][0]["underlined"].reverse())
    assert hurt(lambda p: p["passage"][0]["underlined"][1].update(length=9))
    assert hurt(lambda p: p.pop("frameBars"))
    assert hurt(lambda p: p.update(preamble="A plain page."))    # its passage is then no one's
    assert not passage_lights.faults({"preamble": "A plain page."}, ROWS)
    assert not jumping_lights.faults(filed, ROWS)
    assert jumping_lights.faults({**filed, "preamble": "A plain page."}, ROWS)    # and so are its frame bars


if __name__ == "__main__":
    _calls.run(globals())
