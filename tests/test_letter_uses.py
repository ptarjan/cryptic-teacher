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


def given():
    """SOS, whose words give it a letter each, the clue of the middle square's number that square's."""
    puzzle = page("2", "2", None, preamble="One letter from the missing word in each clue must be transferred to one of the blank squares; the "
                  "numbered squares correspond to clues of the same number. " + SAID)
    for n, item in enumerate(puzzle["offGrid"], 1):
        item["label"] = str(n)
    puzzle["marked"] = [{"x": 1, "y": 0, "text": "3"}]
    letter_uses.mark(puzzle)
    return puzzle


HELD = {(0, 0): "S", (1, 0): "O", (2, 0): "S"}


def test_each_word_gives_a_letter_used_as_often_as_its_clue_says():
    words = {"1-offgrid": "SICK", "2-offgrid": "BUS", "3-offgrid": "TOP"}
    puzzle = given()
    assert letter_uses.moves(puzzle) and not letter_uses.moves(page("2", "2"))
    assert letter_uses.moved_fault(puzzle, HELD, words) is None
    for cid, word in (("1-offgrid", "TOP"), ("3-offgrid", "SICK"), ("3-offgrid", "TIP"), ("3-offgrid", "")):
        assert letter_uses.moved_fault(puzzle, HELD, {**words, cid: word}), (cid, word)
    assert letter_uses.moved_fault(puzzle, HELD, {k: words[k] for k in list(words)[:2]})
    assert letter_uses.moved_fault(puzzle, {**HELD, (3, 0): "A"}, words)            # a square more than there are words
    puzzle["marked"] = [{"x": 0, "y": 0, "text": "3"}]
    assert letter_uses.moved_fault(puzzle, HELD, words)                             # TOP has nothing for the numbered square
    puzzle["marked"] = []
    assert letter_uses.moved_fault(puzzle, {(0, 0): "S", (1, 0): "S", (2, 0): "S"}, words)


def test_two_words_do_not_share_a_square():
    puzzle = page(None, None, preamble=given()["preamble"])
    held = {(0, 0): "A", (1, 0): "B"}
    assert letter_uses.moved_fault(puzzle, held, {"1-offgrid": "CAB", "2-offgrid": "ART"}) is None
    assert letter_uses.moved_fault(puzzle, held, {"1-offgrid": "ACT", "2-offgrid": "ART"})


def test_a_filed_page_is_held_to_it():
    puzzle = given()
    puzzle["entries"][0]["solution"] = "SOS"
    for item, word in zip(puzzle["offGrid"], ("SICK", "BUS", "TOP")):
        item["solution"] = word
    assert not letter_uses.faults(puzzle)
    puzzle["offGrid"][2]["solution"] = "TIP"
    assert letter_uses.faults(puzzle)


if __name__ == "__main__":
    _calls.run(globals())
