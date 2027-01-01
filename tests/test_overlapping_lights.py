#!/usr/bin/env python3
"""A page whose lights of one row share their end squares (`sharedLights`): a made-up 5x5 number page whose clue lines name
every light, filed from its typing and held where the names and the printed numbers disagree."""
import _path  # puts tools/ on sys.path
import file_gale_listener as fgl
import file_typed_pages as typed
import puzzle_integrity

ROWS = ["....."] * 5
NUMBERS = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (0, 3): 4, (0, 4): 5, (1, 0): 6, (1, 2): 7, (2, 0): 8, (2, 1): 9, (2, 2): 10, (2, 3): 11,
           (2, 4): 12, (3, 0): 13, (3, 2): 14, (4, 0): 15, (4, 2): 16}
SAID = "All entries are of three digits. The rows and columns each contain two overlapping entries."
LINES = ["Odd: 1ac, 3ac, 6ac, 7ac, 8ac, 10ac, 13ac, 14ac, 15ac, 16ac", "Even: 1dn, 2dn, 3dn, 4dn, 5dn, 8dn, 9dn, 10dn, 11dn, 12dn"]


def page(lines=LINES, preamble=SAID):
    laid = {"id": "listener-9999", "number": 9999, "name": "Made up", "date": "2000-01-01", "source": {"url": "u"}, "clues": {}}
    return typed.unnumbered_puzzle(fgl, laid, ROWS, [{"noAnswer": True, "clue": {"text": t}} for t in lines], NUMBERS, preamble)


def test_lights_that_share_an_end_square_are_filed_by_their_names():
    p, _, why = page()
    assert why is None, why
    assert p["sharedLights"] and p["looseClues"] and len(p["entries"]) == 20
    at = {(e["number"], e["direction"]): (e["position"]["x"], e["position"]["y"], e["length"]) for e in p["entries"]}
    assert at[1, "across"] == (0, 0, 3) and at[3, "across"] == (2, 0, 3) and at[12, "down"] == (4, 2, 3)
    flags = []
    puzzle_integrity.check_numbering(p, flags)
    assert flags == [], flags


def test_a_light_the_lines_leave_out_or_make_up_is_held():
    assert page([LINES[0].replace(", 3ac", ""), LINES[1]])[2]
    assert page([LINES[0] + ", 17ac", LINES[1]])[2]
    assert page([LINES[0] + ", 2ac", LINES[1]])[2]


def test_only_a_preamble_that_says_so_lets_lights_overlap():
    assert page(preamble="All entries are of three digits.")[2]


def test_the_packet_says_what_the_letters_are_and_not_which_line_is_which():
    said = "\n".join(solve_packet.line_lines(page()[0]))
    assert "Solve the numbered lights first" in said and "[K] Clue K\n" in said


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
