#!/usr/bin/env python3
"""A page whose first row and column head the others with a letter each (`headLetters`): a made-up 7x7 page filed from its
typing, held to its rules, and solved."""
import copy

import _path  # puts tools/ on sys.path
import annex
import apply_solution
import file_gale_listener as fgl
import file_typed_pages as typed
import hand_answers
import head_letters
import puzzle_integrity
import reconstruct_grid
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


def test_a_printed_solution_shows_which_line_each_light_answers():
    p = page()[0]
    printed = {(x, y): ch for y, row in enumerate(SOLVED) for x, ch in enumerate(row)}
    wanted = {eid: given["line"] for eid, given in filled(p, SOLVED).items() if "line" in given}
    assert head_letters.lines_shown(p, printed) == (wanted, None)
    assert hand_answers.lines_fault(p, wanted) is None
    assert "two rows or columns" in head_letters.lines_shown(p, {**printed, (0, 1): "K"})[1]
    assert "no clue line has the letter" in head_letters.lines_shown(p, {**printed, (0, 1): "Z"})[1]


def head_lines(**counts):
    """The .loose lines of the head lights, each under its printed number, as a reader types them (Listener 2162)."""
    size = {"1": "3", "2": "3", "3": "3", "4": "3", **counts}
    return [{"label": n, "clue": {"text": CLUES[k], "enumeration": size[n]}} for n, k in zip("1234", CLUES)]


def test_head_lights_typed_among_the_loose_lines_are_their_own_lights():
    lights, rest = reconstruct_grid.light_cells(ROWS), [{"label": "A", "clue": {"text": "Clue A"}}]
    clues, lines, why = head_letters.placed(lights, NUMBERS, head_lines() + rest, SAID)
    assert why is None and lines == rest and {k: c["text"] for k, c in clues.items()} == CLUES
    assert head_letters.placed(lights, NUMBERS, rest, SAID) == ({}, rest, None)
    assert head_letters.placed(lights, NUMBERS, head_lines(), "Made up.") == ({}, head_lines(), None)
    for wrong, needle in ((head_lines()[1:], "wants one clue"), (head_lines() + head_lines()[:1], "wants one clue"), (head_lines(**{"2": "5"}), "does not count")):
        assert needle in head_letters.placed(lights, NUMBERS, wrong, SAID)[2], needle
    assert "wants one clue" in head_letters.placed(lights, {**NUMBERS, (1, 1): 5}, head_lines(), SAID)[2]


def test_a_page_that_prints_no_count_has_its_head_lights_lengths_from_its_diagram():
    lights, rest = reconstruct_grid.light_cells(ROWS), [{"label": "A", "clue": {"text": "Clue A"}}]
    bare = [{"label": line["label"], "clue": {"text": line["clue"]["text"]}} for line in head_lines()]
    clues, lines, why = head_letters.placed(lights, NUMBERS, bare + rest, SAID)
    assert why is None and lines == rest and clues == {k: {"text": text} for k, text in CLUES.items()}
    # one count printed, by a head light or by a lettered clue: the others were left out by the reader, not by the page
    assert "does not count" in head_letters.placed(lights, NUMBERS, head_lines()[:1] + bare[1:] + rest, SAID)[2]
    counted = [{"label": "A", "clue": {"text": "Clue A", "enumeration": "3,3"}}]
    assert "does not count" in head_letters.placed(lights, NUMBERS, bare + counted, SAID)[2]
    # a head light without a number, or a square of the head row in no light: the diagram does not say where each ends
    short = {at: n for at, n in NUMBERS.items() if n != 2}
    assert "do not fill" in head_letters.placed(lights, short, bare[:1] + bare[2:], SAID)[2]
    cut = {k: cells for k, cells in lights.items() if (0, 4) not in cells}
    assert not head_letters.filled(cut, short) and head_letters.filled(lights, NUMBERS)


def test_a_line_typed_and_not_filed_is_still_told(tmp_path):
    p = page()[0]
    for more, lost in (("", False), ("- [5] Five (3)\n", True), ("- [1] One (3)\n", True), ("- [M] Clue M\n", True)):
        (tmp_path / "x.loose").write_text("".join(f"- [{n}] {text} (3)\n" for n, text in zip("1234", CLUES.values()))
                                          + "".join(f"- [{ch}] Clue {ch}\n" for ch in NAMES) + more)
        assert bool(typed.unfiled_lines(p, {"one": tmp_path}, "x", {})) is lost, more


def test_the_row_printed_under_the_grid_keeps_its_first_letter():
    p = page()[0]
    for where, head in (("below 0", (0, 0)), ("above 0", (0, 2)), ("left 0", (8, 0))):
        said, why = annex.read(f"beside: {where}\nK......\n")
        both, why = annex.laid(copy.deepcopy(p), said)
        assert why is None and faults(both) == [], (where, why, faults(both))
        a = both["annex"]
        assert both["printed"] == [{"x": a["x"], "y": a["y"], "letter": "K"}] and len(both["unclued"][0]["cells"]) == 7
        assert (both["headLetters"]["x"], both["headLetters"]["y"]) == head
    assert annex.read("beside: below 0\nKATE\n")[1] and annex.read("beside: below 0\nK.#.\n")[1]
    assert "1-unclued pos1 is K" in "\n".join(solve_packet.unclued_lines(both))


def test_the_packet_says_what_the_letters_are_and_not_which_line_is_which():
    said = "\n".join(solve_packet.line_lines(page()[0]))
    assert "Solve the numbered lights first" in said and "[K] Clue K\n" in said


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
