#!/usr/bin/env python3
"""One clue for two answers that share squares of one light (`overlap`): the count is the two answers', and a light
without the key is held to its count as before."""
import _calls
import _path  # puts tools/ on sys.path
import puzzle_integrity


def light(count="8,8", length=13, solution="OVERSHOTCHPOT", **keys):
    e = {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": length,
         "clue": {"text": "Exceeded broth", "enumeration": count}, "solution": solution, **keys}
    return {"id": "azed-9999", "dimensions": {"rows": 1, "cols": 13}, "entries": [e]}


def lengths(puzzle):
    """The length checks' findings, as solved and as unsolved."""
    flags = []
    puzzle_integrity.check_length(puzzle, puzzle["entries"], flags)
    puzzle_integrity.check_overlaps(puzzle, flags)
    return [why for _, _, why in flags]


def test_two_answers_fill_the_light():
    assert lengths(light(overlap=3)) == []


def test_without_the_key_the_count_is_wrong():
    assert len(lengths(light())) == 1 and "16" in lengths(light())[0]


def test_the_count_is_held_to_the_overlap():
    assert "fill 14 squares" in lengths(light(overlap=2))[0]
    assert "fill 12 squares" in lengths(light("7,8", overlap=3))[0]


def test_the_letters_are_held_to_the_light():
    assert "grid wants 13" in lengths(light(solution="OVERSHOTHOTCHPOT", overlap=3))[0]


def test_it_is_two_answers():
    assert "not two answers'" in lengths(light("16", overlap=3))[0]
    assert "not two answers'" in lengths(light("4,4,8", overlap=3))[0]
    assert "no square of its own" in lengths(light("3,13", overlap=3))[0]


def test_it_stands_alone():
    assert "overlap beside group" in lengths(light(overlap=3, group=["1-across"]))[0]


if __name__ == "__main__":
    _calls.run(globals())
