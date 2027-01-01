"""The words a page typed as lists prints in italics, seen by eye, go on their clues (Listener 3563)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_typed_pages as ft


def listed():
    return {"entries": [{"number": 1, "direction": "across", "clue": {"text": "Bring up story told of Cheers regular?"}}]}


def test_the_words_seen_in_italics_are_marked():
    puzzle = listed()
    assert ft.lay_on_listed(puzzle, {"italicClues": {"1-across": ["Bring up story told of", "regular?"]}}) is None
    clue = puzzle["entries"][0]["clue"]
    assert [clue["text"][i["at"]:i["at"] + i["length"]] for i in clue["italics"]] == ["Bring up story told of", "regular?"]
    assert "italicClues" not in puzzle


def test_words_the_clue_has_not_hold_the_page():
    assert ft.lay_on_listed(listed(), {"italicClues": {"1-across": "Bring down"}})


def test_other_attributes_go_on_the_puzzle():
    puzzle = listed()
    assert ft.lay_on_listed(puzzle, {"printed": [["A"]]}) is None and puzzle["printed"] == [["A"]]
    assert "italics" not in puzzle["entries"][0]["clue"]


test_the_words_seen_in_italics_are_marked()
test_words_the_clue_has_not_hold_the_page()
test_other_attributes_go_on_the_puzzle()
