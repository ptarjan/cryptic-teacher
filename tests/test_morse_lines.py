#!/usr/bin/env python3
"""A page that prints a cross at each corner of its squares and clues the lines of crosses, whose answers in Morse are the grid's
bars (openGrid `plain` with `morse`): a made-up page typed by two readers files, its fill goes on, and one change breaks each check."""
import copy
import datetime

import _path  # puts tools/ on sys.path
import apply_solution
import file_gale_listener as fgl
import file_typed_pages as typed
import open_grid
import puzzle_integrity
import puzzle_tags
import solve_packet

# BIT ICE TEN reads the same down, and a bar cuts off the last column, itself a word. Five upright lines of three spaces, four
# level ones of four: O is three dashes, S three dots, MM four dashes, H four dots.
ROWS = ["BITA", "ICED", "TENO"]
LINES = ["O", "S", "S", "O", "O", "MM", "H", "H", "MM"]
WORDS = {"across": ["BIT", "ICE", "TEN"], "down": ["BIT", "ICE", "TEN", "ADO"]}
SAID = "One element goes in each space between two crosses of a lettered line."
SPACES = "each space between two crosses"


def filed(way="plain morse", drop=""):
    clues = {ch: {"clue": f"Line {ch}"} for ch in "abcdefghi" if ch not in drop}
    clues |= {f"{n}-{to}": {"clue": f"Word {n} {to}"} for to, words in WORDS.items() for n in range(1, len(words) + 1)}
    reading = {"id": "listener-1", "number": 1, "series": "listener", "date": "1960-01-07",
               "name": "Listener crossword No 1: Made up", "clues": {},
               "source": {"publisher": "The Listener", "retrievedFrom": "gale", "file": "", "url": "https://example.com/1"}}
    page = {name: {"clues": copy.deepcopy(clues), "preamble": SAID} for name in ("one", "two")}
    return typed.grid_puzzle(fgl, reading, page, dict.fromkeys(page, (["...."] * 3, None, {})), told=(SPACES, way))


def solved():
    p, why = filed()
    assert why is None, why
    for e, row in zip(p["entries"], ROWS, strict=True):
        e["solution"] = row
    for item, answer in zip(p["offGrid"], [*LINES, *WORDS["across"], *WORDS["down"]], strict=True):
        item["solution"] = answer
    return p


def flags_of(p):
    puzzle_integrity.check_puzzle(p, datetime.date(2026, 1, 1), flags := [])
    return [flag for flag in flags if flag[0] in ("SHAPE", "PATHS", "GRID", "CELLS")]


def test_the_page_two_readers_typed_files_with_its_lettered_lines_first():
    p, why = filed()
    assert why is None and p["openGrid"] == {"way": "plain", "morse": True}, why
    assert [(i.get("heading"), i["label"]) for i in p["offGrid"]][7:11] == [(None, "h"), (None, "i"), ("Across", "1"), (None, "2")]
    assert open_grid.faults(p) == [] == puzzle_integrity.loose_faults(p)
    assert flags_of(p) == [], flags_of(p)
    assert puzzle_tags.has_tag(puzzle_tags.tags(p), "blank-grid")
    said = "\n".join(solve_packet.line_lines(p))
    assert "exactly one dot or dash" in said and "a dash is a bar" in said
    assert "exactly one dot" not in "\n".join(solve_packet.line_lines({**p, "openGrid": {"way": "plain"}}))


def test_every_line_of_crosses_has_a_clue_named_by_a_letter():
    assert "the first 9 clues are not of its lines of crosses" in open_grid.faults(filed(drop="c")[0])[0]
    assert "neither an Across nor a Down" in open_grid.faults(filed("plain")[0])[0]
    assert "no way an open grid is read" in filed("either morse")[1]


def test_a_solved_page_has_its_bars_from_the_lines():
    p = solved()
    assert open_grid.faults(p) == [] == puzzle_integrity.loose_faults(p)
    p["offGrid"][3]["solution"] = "S"       # no bar before the last column
    assert open_grid.faults(p) == [
        "openGrid morse: the bars cut 3 answers across, and its list has 3: number 1 is BITA in the grid and BIT in the list"]
    p["offGrid"][3]["solution"] = "E"
    assert open_grid.faults(p) == ["openGrid morse: d: E is 1 dots and dashes, for 3 spaces"]
    p = solved()
    p["offGrid"][-1]["solution"] = "TEN"    # reads down, but in another column
    assert "number 4 is ADO in the grid and TEN in the list" in open_grid.faults(p)[0]
    p = {**solved(), "bars": ["..r."] * 3}
    assert "the page prints a bar" in open_grid.faults(p)[0]


def test_a_fill_is_held_to_the_bars_its_lines_make():
    p = filed()[0]
    fill = {f"{y}-across": {"answer": row} for y, row in enumerate(ROWS, 1)}
    fill |= {f"{k}-offgrid": {"answer": item["solution"], "definition": "x"} for k, item in enumerate(solved()["offGrid"], 1)}
    assert apply_solution.loose_fill(copy.deepcopy(p), copy.deepcopy(fill))[1] == []
    fill["3-offgrid"]["answer"] = "O"       # three dashes: a bar down the middle of BIT, ICE and TEN
    assert "is none in the grid and BIT in the list" in apply_solution.loose_fill(p, fill)[1][0]


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
