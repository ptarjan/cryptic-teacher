#!/usr/bin/env python3
# A page some of whose answers, it does not say which, have one letter more that goes in the square their number is
# printed in (`startHidden` `centreIn`, Listener 3691): every light is filed round its number, and the fill finds the rest.
#
#     python3 tests/test_optional_hubs.py
import copy
import os
import sys

import _calls
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import groups
import puzzle_integrity
import ring_lights
import solve_packet
import typed_boards

HUBS = {"1": (1, 2), "2": (2, 3), "3": (3, 1)}   # each two share two hexagons
CLUES = {k: ("A clue", None) for k in HUBS}
LETTERS = {(x, y): chr(65 + 5 * y + x) for y in range(5) for x in range(5)}


def page(count=1):
    grid = {"shape": "hex", "sevens": count}
    squares = {(x, y): "." for x in range(5) for y in range(5)}
    entries, _, why = typed_boards.lights_round(CLUES, squares, HUBS, grid)
    assert why is None, why
    names = [[""] * 5 for _ in range(5)]
    for name, (x, y) in HUBS.items():
        names[y][x] = name
    return {"id": "listener-1", "dimensions": {"cols": 5, "rows": 5}, "lightPaths": "line", "board": {"shape": "hex"},
            "startHidden": typed_boards.sevens_rule(grid), "squareLabels": names, "entries": entries,
            "preamble": "Of the three answers, 1 is of seven letters and the rest six."}


def fill(*longer):
    """Each light read anticlockwise from its fourth square, the numbers in `longer` with their own square first."""
    out = {}
    for name, (x, y) in HUBS.items():
        squares = ring_lights.ring(x, y, {}, ring_lights.SIX)[::-1]
        squares = squares[3:] + squares[:3]
        out[f"{name}-across"] = "".join(LETTERS[at] for at in ([(x, y)] if name in longer else []) + squares)
    return out


def solved(puzzle, words):
    assert ring_lights.turn(puzzle, words) == []
    for e in puzzle["entries"]:
        e["solution"] = words[groups.entry_id(e)]
    return puzzle


def test_an_unsolved_light_is_the_six_round_its_number():
    puzzle = page()
    assert puzzle["startHidden"] == {"centre": "first", "centreIn": 1}
    assert [e["length"] for e in puzzle["entries"]] == [6, 6, 6]
    assert not [w for e in puzzle["entries"] for w in ring_lights.light_faults(puzzle, e, str(e["number"]))]
    assert ring_lights.spell_faults(puzzle) == []


def test_the_rule_of_all_or_none_is_as_it_was():
    assert typed_boards.sevens_rule({"sevens": "all"}) == {"centre": "any"}
    assert typed_boards.sevens_rule({}) == {}


def test_the_longer_answer_takes_its_numbers_square_first():
    puzzle = solved(page(), fill("2"))
    one, two, three = puzzle["entries"]
    assert (one["length"], two["length"], three["length"]) == (6, 7, 6)
    assert groups.cells(two)[0] == HUBS["2"]
    for e in puzzle["entries"]:
        assert "".join(LETTERS[at] for at in groups.cells(e)) == e["solution"]
        assert ring_lights.light_faults(puzzle, e, str(e["number"])) == []
    assert ring_lights.spell_faults(puzzle) == []
    assert len(ring_lights.unlaid(puzzle, two)) == 6


def test_another_number_of_longer_answers_is_refused():
    for longer in ((), ("1", "2")):
        puzzle = page()
        was = copy.deepcopy(puzzle)
        assert ring_lights.turn(puzzle, fill(*longer)) != [] and puzzle == was


def test_a_solved_grid_with_another_number_of_them_is_a_fault():
    puzzle = solved(page(), fill("2"))
    puzzle["startHidden"]["centreIn"] = 2
    puzzle["preamble"] = "Of the three answers, 2 are of seven letters."
    assert ring_lights.spell_faults(puzzle) != []


def test_the_count_is_the_preambles():
    assert ring_lights.spell_faults({**page(), "preamble": "Of the three answers, some are of seven letters."}) != []


def test_a_light_left_blank_goes_back_to_six_and_is_laid_again():
    puzzle = solved(page(), fill("2"))
    light = puzzle["entries"][1]
    light["solution"] = None
    laid = copy.deepcopy(light["cells"])
    ring_lights.set_cells(light, ring_lights.unlaid(puzzle, light))
    assert light["length"] == 6
    again = ring_lights.settled(puzzle, "2-across", fill("2")["2-across"])["entries"][1]
    assert again["cells"] == laid and again["length"] == 7


def test_the_solver_is_told():
    assert any("1 of the answers" in line for line in solve_packet.figure_board_lines(page()))


if __name__ == "__main__":
    _calls.run(globals())
