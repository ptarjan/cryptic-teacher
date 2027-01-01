#!/usr/bin/env python3
# A bracketed number the page says counts the uses of a letter stays on the clue's words, and is never an answer's length (letter_uses).
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import letter_uses
import puzzle_integrity

SAID = ("In cases where the same letter appears more than once in the solution, the number of times it is used is marked in "
        "brackets after the clue.")


def page(*counts, preamble=SAID):
    return {"id": "listener-1", "preamble": preamble, "looseClues": True, "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"lines": []}}],
            "offGrid": [{"clue": {"text": f"Clue {k}", **({"enumeration": n} if n else {})}} for k, n in enumerate(counts)]}


def test_the_number_goes_back_on_the_words():
    puzzle = page("2", "2", None)
    letter_uses.mark(puzzle)
    assert [item["clue"] for item in puzzle["offGrid"]] == [
        {"text": "Clue 0 (2)", "pairedCount": True}, {"text": "Clue 1 (2)", "pairedCount": True}, {"text": "Clue 2"}]
    assert not letter_uses.faults(puzzle)
    other = page("2", "2", preamble="Solve it.")
    was = copy.deepcopy(other)
    letter_uses.mark(other)
    assert other == was and not letter_uses.faults(other)


def test_a_wrong_page_is_refused():
    assert len(letter_uses.faults(page("2", "2"))) == 2                 # filed as lengths
    flags = []
    puzzle_integrity.check_loose(page("2", "2"), flags)
    assert any("how often a letter is used" in why for _, _, why in flags)
    for wrong in (("2",), ("2", "2", "2"), ("3", "3"), ("1",)):         # a clue lost, a number misread, a letter used once
        puzzle = page(*wrong)
        letter_uses.mark(puzzle)
        assert letter_uses.faults(puzzle), wrong
    puzzle = page("2", "2")
    letter_uses.mark(puzzle)
    del puzzle["offGrid"][0]["clue"]["pairedCount"]
    assert letter_uses.faults(puzzle)


if __name__ == "__main__":
    _calls.run(globals())
