#!/usr/bin/env python3
"""Two clues to a number, whose answers run together round it less the letters where they meet, the even-numbered lights
jumbled (`joinLoses`, `startHidden.jumbled`, Listener 3628)."""
import os
import sys

import _calls
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import groups
import puzzle_integrity as pi
import ring_lights
import typed_boards

SAID = ("In each pair of clues, two or more letters from the end of the first answer, together with two or more letters from the "
        "beginning of the second, form a woman to be discarded. This leaves an eight-letter entry: odd-numbered entries can be "
        "clockwise or anticlockwise around the number; even-numbered entries are jumbled.")
ROWS, NUMBERS = ["....."] * 3, {(1, 1): 1, (1, 3): 2}


def lines(*counts):
    return [{"label": label, "clue": {"text": "One", "enumeration": n}} for label, n in zip(("1", "1-2", "2", "2-2"), counts)]


def page():
    body, why = typed_boards.joined_rings(ROWS, NUMBERS, lines("6", "7", "7", "6"), SAID)
    assert why is None, why
    return {**body, "id": "listener-1", "preamble": SAID, "dimensions": {"cols": 5, "rows": 3}}


def test_each_light_has_two_clues_and_the_even_ones_are_jumbled():
    puzzle = page()
    assert puzzle["startHidden"] == {"jumbled": ["2-across"]} and [e["joinLoses"] for e in puzzle["entries"]] == [2, 2]
    assert pi.also_clued_faults(puzzle) == [] and ring_lights.spell_faults(puzzle) == []
    assert "stands alone" in str(ring_lights.spell_faults({**puzzle, "startHidden": True})), "the preamble jumbles the even ones"


def test_a_pair_that_is_missing_or_too_short_is_held():
    assert "not two for each" in typed_boards.joined_rings(ROWS, NUMBERS, lines("6", "7", "7"), SAID)[1]
    assert "too short" in typed_boards.joined_rings(ROWS, NUMBERS, lines("6", "5", "7", "6"), SAID)[1]


def test_what_is_left_of_two_answers():
    assert ring_lights.joined("ABCDEF", "TUVWXYZ", 8, 2) == {"ABCVWXYZ", "ABCDWXYZ"}
    puzzle = page()
    light = puzzle["entries"][0]
    light.update(solution="ABCDWXYZ", annotation={"spelling": "ABCDEF"})
    light["alsoClued"][0]["annotation"] = {"spelling": "TUVWXYZ"}
    assert pi.also_clued_faults(puzzle) == []
    light["solution"] = "ABCDEXYZ"
    assert "do not run together" in str(pi.also_clued_faults(puzzle)), "one letter alone is lost of the first"


def test_a_jumbled_light_takes_what_the_others_leave():
    words = {"1-across": "ABCDEFGH", "2-across": "LMKJIEDC"}
    edge = [(2, 0), (3, 0), (4, 0), (4, 1), (4, 2), (3, 2)]

    def turned(size, solution, words):
        puzzle = {**page(), "unclued": [{"cells": [{"x": x, "y": y} for x, y in edge[:size]], "solution": solution}]}
        return ring_lights.turn(puzzle, words), {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), words[groups.entry_id(e)])}
    why, held = turned(6, "CIJKLM", words)
    assert why == [] and [held[2, y] for y in range(3)] == ["C", "D", "E"] and held[3, 2] == "M", why
    assert turned(1, "C", words)[0] != [], "nothing places five letters in five squares"
    assert turned(1, "C", {**words, "2-across": "ZZEZDZCZ"})[0] == [], "five letters alike need no placing"
    assert turned(1, "C", {**words, "2-across": "ZZEZDZXZ"})[0] != [], "the lights do not agree"


if __name__ == "__main__":
    _calls.run(globals())
