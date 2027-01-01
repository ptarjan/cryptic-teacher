#!/usr/bin/env python3
# Three pages whose words go about their numbers in ways of their own: round a thick line (Listener 2565), in a cross whose
# letters are placed by the alphabet (Listener 1329), and words of seven or nine letters entered as eight (Listener 2807).
#
#     python3 tests/test_round_lines.py
import os
import sys

import _calls
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import groups
import ring_lights
import typed_boards

ROUND_LINE = ("The answer to each clue is to be entered in the squares surrounding the heavy line with the corresponding number. "
              "The squares round the perimeter of the diagram will contain a quotation. The answers may run clockwise or anticlockwise.")
CROSS = ("Each letter must be fitted into a square of its cross so that the letters bordering it on the other side of a thick line "
         "are all adjacent to it in the alphabet.")
DOUBLE = ("The eight squares surrounding the 18 even numbers are to be filled with eight-letter words. Squares surrounding the odd numbers "
          "are to be filled with seven- or nine-letter words alternately. For seven-letter words the middle letter must DOUBLE, for "
          "nine-letter ones it must QUIT. The word may proceed clockwise or anti-clockwise.")


def test_a_light_goes_round_the_line_its_number_stands_beside():
    rows = [".b..", "....", ".r..", ".r..", "...."]
    assert typed_boards.ring_rule(rows, {(1, 1): 1, (2, 2): 2}, ROUND_LINE) == ({"squares": "light"}, None)
    assert ring_lights.round_line(rows, 2, 3) is None, "the line begins above"
    assert ring_lights.round_line(rows, 3, 0) is None, "no line is beside it"


def test_the_quotation_round_such_a_page_is_an_unclued_light():
    rows, rule = [".b.", "..."], {"squares": "light"}
    body, why = typed_boards.ring_puzzle(rows, {(1, 1): 1}, {1: ("One", "6")}, rule, ROUND_LINE)
    assert why is None and [len(u["cells"]) for u in body["unclued"]] == [6], why
    body, why = typed_boards.ring_puzzle(rows, {(1, 1): 1}, {1: ("One", "6")}, rule, "No quotation")
    assert why is None and "unclued" not in body, why


def test_words_entered_as_eight_letters():
    rows, numbers = ["..."] * 3, {(1, 1): 1}
    assert typed_boards.ring_rule(rows, numbers, DOUBLE)[1] is None
    assert typed_boards.ring_rule(rows, numbers, DOUBLE.replace("DOUBLE", "stay"))[1].startswith("held: the preamble gives answers of seven")


def test_letters_of_a_cross_are_placed_by_the_alphabet():
    rows, numbers = [".....", ".....", "....."], {(1, 1): 1}
    rule, why = typed_boards.ring_rule(rows, numbers, CROSS)
    assert why is None and (rule["beside"], rule["way"], rule["centre"]) == ("alphabet", "any", "any"), why
    assert len(ring_lights.ways([(1, 0), (2, 1), (1, 2), (0, 1), (1, 1)], rule)) == 120
    assert ring_lights.alike("A", "B") and not ring_lights.alike("A", "C")


if __name__ == "__main__":
    _calls.run(globals())
