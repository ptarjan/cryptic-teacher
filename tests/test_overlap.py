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
    def loose(answers=2, lights=1, **keys):
    """A page of clues with no lights of their own, the one line here named by `lights` of them."""
    e = {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 13, "clue": {"lines": [1]}, "solution": "OVERSHOTCHPOT", **keys}
    return {"id": "listener-9999", "dimensions": {"rows": 2, "cols": 13}, "looseClues": True,
            "entries": [{**e, "number": n, "position": {"x": 0, "y": n - 1}} for n in range(1, lights + 1)],
            "offGrid": [{"clue": {"text": "Exceeded broth", "enumeration": "8,8"}, "answers": answers, "solution": "OVERSHOTCHPOT"}]}


ALONE = "1-across: overlap, but it does not name, alone, one clue line of two answers"


def lights_named(puzzle):
    return [why for why in puzzle_integrity.loose_faults(puzzle) if "lights name it" in why]


def test_a_clue_line_of_two_answers_shares_one_light():
    assert puzzle_integrity.overlap_faults(loose(overlap=3)) == [] and lights_named(loose(overlap=3)) == []


def test_without_the_key_the_line_lacks_a_light():
    assert len(lights_named(loose())) == 1 and "2 answers, but 1 lights name it" in lights_named(loose())[0]


def test_a_line_is_held_to_its_share():
    assert len(puzzle_integrity.overlap_faults(loose(overlap=2))) == 1


def test_a_line_of_one_answer_or_two_lights_shares_none():
    assert puzzle_integrity.overlap_faults(loose(answers=1, overlap=3)) == [ALONE]
    assert ALONE in puzzle_integrity.overlap_faults(loose(lights=2, overlap=3))


_calls.run(globals())
