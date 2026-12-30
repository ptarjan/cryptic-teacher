#!/usr/bin/env python3
"""A light's further clues (`alsoClued`), the table inside a preamble (`preambleTable`) and a circled square, as
puzzle_integrity.py holds them to the page."""
import _calls
import _path  # puts tools/ on sys.path
import puzzle_integrity as pi
import solve_packet

SAYS = "In seven instances, two answers must be jumbled together."
FURTHER = [{"text": "Wives found in Glasgow bars"}]


def puzzle(preamble=SAYS, clue=None, **keys):
    return {"id": "x-1", "preamble": preamble, "entries": [
        {"number": 1, "direction": "across", "clue": clue or {"text": "Fish"}, "alsoClued": FURTHER, **keys}]}


def test_a_further_clue_is_what_the_preamble_says():
    assert pi.also_clued_faults(puzzle()) == []
    assert "does not say" in pi.also_clued_faults(puzzle(preamble="Solve."))[0]


def test_a_further_clue_stands_by_a_clue_with_words_and_no_one_answer_key():
    assert "no words" in pi.also_clued_faults(puzzle(clue={"missing": True}))[0]
    assert pi.also_clued_faults(puzzle(overlap=2)) == ["1-across: alsoClued beside overlap"]


def table(after, **keys):
    return pi.preamble_table_faults({"preamble": "On bells: ring bells.", "preambleTable": {"after": after, "rows": [["1"], ["2"]]}, **keys})


def test_a_table_stands_after_words_found_once():
    assert table("On bells:") == []
    assert "2 times" in table("bells")[0] and "0 times" in table("drums")[0]
    assert "preambleReport" in table("On bells:", preambleReport={"from": "answers", "text": "x"})[0]


TABLE = {"after": "rings:", "rows": [["1 2 3", "1 2 3 4"], ["2 1 3", "2 1 4 3"]]}


def test_the_table_is_not_in_the_preamble_too():
    for run in ("1 2 3 1 2 3 4 2 1 3 2 1 4 3", "1 2 3 2 1 3 1 2 3 4 2 1 4 3", "123 1234 / 213 2143"):
        faults = pi.preamble_table_faults({"preamble": f"So rings: {run} and so on.", "preambleTable": TABLE})
        assert "run on as words" in faults[0], run
    assert pi.preamble_table_faults({"preamble": "So rings: and on.", "preambleTable": TABLE}) == []
    assert pi.table_run("So a b c d", {"rows": [["A", "B"], ["C", "D"]]}) is None


def test_the_solver_is_given_what_stands_by_the_grid():
    lines = solve_packet.preamble_lines({"figures": [{"kind": "box", "rows": [["", "Q", ""]]},
                                                     {"kind": "code", "name": "KEY", "edges": {"top": ["1", "2"]}, "rows": [["P", ""]]}]})
    assert "  . | Q | ." in lines and "  P | ." in lines and "  its top side is named 1 | 2" in lines


def test_the_solver_is_given_the_table():
    lines = solve_packet.preamble_lines({"preamble": "On bells: ring.", "preambleTable": {"after": "bells:", "rows": [["1 2", "3"], ["2 1"], ["", "4"]]}})
    assert "  1 2 | 3" in lines and "  2 1" in lines and "  . | 4" in lines


if __name__ == "__main__":
    _calls.run(globals())
