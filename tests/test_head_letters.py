#!/usr/bin/env python3
"""A page whose first row and column head the others with a letter each (`headLetters`): a made-up 7x7 page filed from its
typing, held to its rules, and solved."""
import copy

import _path  # puts tools/ on sys.path
import apply_solution
import file_gale_listener as fgl
import file_typed_pages as typed
import head_letters
import puzzle_integrity
import solve_packet

ROWS = ["#bb+bbb", "r..r...", "r..r...", "+bb+bbb", "r..r...", "r..r...", "r..r..."]
NUMBERS = {(0, 1): 1, (0, 4): 2, (1, 0): 3, (4, 0): 4}
SAID = "Each column and row is headed by a different letter. Each lettered item contains clues to two lights of three letters."
CLUES = {"1-across": "One", "2-across": "Two", "3-down": "Three", "4-down": "Four"}
NAMES = "ABCDEFGHIJKL"
#: The head letters K L A G H I along the top and B C D E F J down the side, and any letters below them.
SOLVED = ["#KLAGHI", "BNQTWZC", "CUXADGJ", "DBEHKNQ", "EILORUX", "FPSVYBE", "JWZCFIL"]


def page(names=NAMES, preamble=SAID):
    laid = {"id": "listener-9999", "number": 9999, "name": "Made up", "date": "2000-01-01", "source": {"url": "u"},
            "clues": {k: {"text": text, "enumeration": "3"} for k, text in CLUES.items()}}
    puzzle, _, why = typed.unnumbered_puzzle(fgl, laid, ROWS, [{"label": ch, "clue": {"text": f"Clue {ch}"}} for ch in names], NUMBERS, preamble)
    return puzzle, why


def faults(puzzle):
    flags = []
    for check in (puzzle_integrity.check_paths, puzzle_integrity.check_loose, puzzle_integrity.check_numbering,
                  puzzle_integrity.check_grid, puzzle_integrity.check_puzzle_text):
        check(puzzle, flags)
    return [why for *_, why in flags]


def filled(puzzle, rows, swap=""):
    """The fill of `rows`, each light at the line of the letter at its head, the two letters of `swap` taken for one another."""
    fill, other = {}, dict(zip(swap, swap[::-1]))
    for e in puzzle["entries"]:
        x, y, across = e["position"]["x"], e["position"]["y"], e["direction"] == "across"
        given = {"answer": "".join(rows[y + i * (not across)][x + i * across] for i in range(e["length"]))}
        if head := head_letters.head_square(puzzle, e):
            name = rows[head[1]][head[0]]
            given["line"] = NAMES.index(other.get(name, name)) + 1
        fill[f"{e['number']}-{e['direction']}"] = given
    return fill


def test_the_words_that_say_it():
    assert head_letters.told(SAID) == 2
    assert head_letters.told("Each row is headed by a different letter.") is None
    assert head_letters.told("Each clue contains clues to two lights.") is None


def test_a_page_is_filed_with_a_lettered_line_for_each_headed_row_and_column():
    p, why = page()
    assert why is None and faults(p) == [], (why, p and faults(p))
    assert p["headLetters"] == {"x": 0, "y": 0} and {item["answers"] for item in p["offGrid"]} == {2}
    assert sum("unnumbered" in e for e in p["entries"]) == 24 and p["entries"][0]["clue"]["text"] == "One"
    assert page(NAMES[:-1])[1] and page(preamble="Made up.")[1]


def test_what_does_not_fit_the_heads_is_a_fault():
    p = page()[0]
    twice = copy.deepcopy(p)
    twice["offGrid"][1]["label"] = "A"
    assert any("a letter of its own" in why for why in faults(twice))
    more = copy.deepcopy(p)
    more["offGrid"][0]["answers"] = 3
    assert any("lettered clues of 2 lights each" in why for why in faults(more))
    assert any("does not say that each row" in why for why in faults({**p, "preamble": "Made up."}))
    assert any("has its own clue" in why for why in faults({**p, "headLetters": {"x": 0, "y": 1}}))
    assert any("crossing nothing" in why for why in apply_solution.check_geometry({k: v for k, v in p.items() if k != "headLetters"}))


def test_a_fill_answers_each_line_in_the_row_or_column_its_letter_heads():
    p = page()[0]
    assert apply_solution.loose_fill(copy.deepcopy(p), filled(p, SOLVED))[1] == []
    crossed = apply_solution.loose_fill(copy.deepcopy(p), filled(p, SOLVED, "KB"))[1]
    assert any("answers the line K, and B is at the head of its row" in why for why in crossed), crossed
    same = [SOLVED[0], "K" + SOLVED[1][1:], *SOLVED[2:]]
    assert any("K heads two" in why for why in apply_solution.loose_fill(copy.deepcopy(p), filled(p, same))[1])


def test_the_packet_says_what_the_letters_are_and_not_which_line_is_which():
    said = "\n".join(solve_packet.line_lines(page()[0]))
    assert "Solve the numbered lights first" in said and "[K] Clue K\n" in said


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
