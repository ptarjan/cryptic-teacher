#!/usr/bin/env python3
# Pages whose words go about their numbers in ways of their own: in any order (Listener 3487), about boxes with no number (Listener 3642), round a thick line (Listener 2565), in a cross whose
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

ANY = ("All the answers are to words of nine letters of which one is fitted into the central square and the remainder in any way surrounding it, but so that: "
       "The perimeter contains a quotation, starting from the bar on the top line and running clockwise.")
BOXES = ("This letter should be placed in the isolated box at the centre of a 3 by 3 square. The remaining letters (in order) should be "
         "entered around it (in either direction, starting at a point to be determined).")
BOX = [".br..", "r+...", "....."]


def test_letters_round_a_number_in_any_order():
    rows, numbers = [row[:3] for row in BOX], {(1, 1): 1}
    rule, why = typed_boards.ring_rule(rows, numbers, ANY)
    assert why is None and rule == {"centre": "any", "way": "any"}, (rule, why)
    body, why = typed_boards.ring_puzzle(["rb.", "r+.", "..."], numbers, {1: ("One", "9")}, rule, ANY)
    assert why is None and [(c["x"], c["y"]) for c in body["unclued"][0]["cells"]][:3] == [(1, 0), (2, 0), (2, 1)], why
    assert "0 are there" in (typed_boards.ring_puzzle(["...", "r+.", "..."], numbers, {1: ("One", "9")}, rule, ANY)[1] or ""), "no bar starts it"
    assert typed_boards.ring_rule(rows, numbers, ANY.replace("nine", "eight"))[1].startswith("held"), "eight letters leave the square empty"


def test_any_order_is_settled_by_the_crossings():
    rule = {"centre": "any", "way": "any"}
    rings = {"1-across": ring_lights.ring(1, 1, rule), "2-across": ring_lights.ring(3, 1, rule)}
    words = {"1-across": "ABCDEFGHI", "2-across": "GHIJKLMNO"}
    assert len(ring_lights.placings(rings, words, rule)) == 2, "nothing tells two of the letters apart"
    given = dict(zip(rings["1-across"], "ABGHIFCDE")) | dict(zip([(3, 0), (4, 0), (4, 1), (4, 2), (3, 2)], "JKLMN"))
    assert ring_lights.clockwise(rings["1-across"]) == rings["1-across"]
    found = ring_lights.placings(rings, words, rule, given)
    assert len(found) == 1 and {found[0]["1-across"][i]: ch for i, ch in enumerate("ABCDEFGHI")}[1, 1] == "E", found
    assert ring_lights.placings(rings, {**words, "2-across": "JKLMNOPQR"}, rule, given) == [], "the shared squares hold no letter of it"
    assert ring_lights.read_so(rings["1-across"][::-1], rings["1-across"], rule) and not ring_lights.read_so(rings["2-across"], rings["1-across"], rule)


def test_words_about_boxes_with_no_number():
    rows = [row[:3] for row in BOX]
    rule, why = typed_boards.ring_rule(rows, {}, BOXES)
    assert why is None and rule == {"squares": "light", "centre": "any"}, why
    body, why = typed_boards.ring_puzzle(rows, {}, {}, rule, BOXES)
    assert why is None and body["noNumbers"] is True and "squareLabels" not in body and len(body["entries"][0]["cells"]) == 9, why
    assert ring_lights.light_faults({**body, "dimensions": {"cols": 3, "rows": 3}}, body["entries"][0], "1") == []
    assert typed_boards.ring_rule(["...", ".+.", "..."], {}, BOXES)[1].startswith("held"), "a box open on two sides is none"
    assert typed_boards.ring_rule(rows, {(1, 1): 1}, BOXES)[1].startswith("held"), "the page prints no number"
    wide = typed_boards.ring_puzzle(BOX, {}, {}, rule, BOXES)[1]
    assert wide.startswith("held: no light goes through"), wide



if __name__ == "__main__":
    _calls.run(globals())
