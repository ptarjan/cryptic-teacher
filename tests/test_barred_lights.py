"""An `openGrid` page that prints its bars and no number (tools/barred_lights.py): a list with fewer clues of two letters than the grid
has runs of two, and a grid that wraps both ways, whose running text cites its lights by numbers from a square the solver finds."""
import copy

import _calls
import _path  # puts tools/ on sys.path
import barred_lights
import file_typed_pages as typed
import open_grid
import solve_packet

SAID = "Only some of the two-letter lights are clued."
# The first line and the first column are the top and the left edge.
EDGED = [
    "...bb.",
    ".b.+..",
    ".rb.bb",
    ".b+r.b",
    "rr...r",
    ".r.+b.",
]
STORY = ("In 1 (4) I met 2A (4) and 2D (3), who sold 3 (3) men 4A (=2A) or 4D (4). By 5 (4) the 6 (2) of 7 (3) had 8A (5), "
         "8D (2), 9 (2) and 10 (5); 4A (4) again.")


def listed(across=("2", "3", "3", "5"), way="plain barred spare-twos", said=SAID):
    clues = {f"{chr(97 + i)}-across": ("One", n) for i, n in enumerate(across)}
    clues.update({f"{name}-down": ("Two", "3") for name in "ABCDE"})
    body, why = typed.open_puzzle([".r...", ".r...", "....."], {}, clues, SAID, (said, way))
    assert why is None, why
    return {"dimensions": {"cols": 5, "rows": 3}, "preamble": SAID, **body}


def told(text=STORY, edged=EDGED):
    lines = [{"noAnswer": True, "clue": {"text": text}}]
    body, why = typed.open_puzzle(barred_lights.framed(edged), {}, {}, "A tale.", ("", "either wraps barred"), [lines, lines])
    assert why is None, why
    return {"dimensions": {"cols": 5, "rows": 5}, "preamble": "A tale.", **body}


def refused(act):
    try:
        act()
    except ValueError as err:
        return str(err)
    return ""


def filled(puzzle, rows, answers=()):
    puzzle = copy.deepcopy(puzzle)
    for e in puzzle["entries"]:
        x, y = e["position"]["x"], e["position"]["y"]
        e["solution"] = rows[y][x:x + e["length"]]
    for item, answer in zip(puzzle["offGrid"], answers):
        item["solution"] = answer
    return puzzle


def test_a_run_of_two_may_go_unclued_where_the_preamble_says_so():
    puzzle = listed()
    assert puzzle["openGrid"] == {"way": "plain", "barred": True, "spareTwos": SAID} and open_grid.faults(puzzle) == []
    assert "any of them may have no clue" in solve_packet.open_way(puzzle)
    rows, answers = ["ABCDE", "FGHIJ", "KLMNO"], ["FG", "CDE", "HIJ", "KLMNO", "AFK", "BGL", "CHM", "DIN", "EJO"]
    assert open_grid.faults(filled(puzzle, rows, answers)) == []
    assert "no run between the bars (across) holds BC" in open_grid.faults(filled(puzzle, rows, ["BC", *answers[1:]]))[0]


def test_a_list_that_does_not_fit_the_runs_is_refused():
    for change, why in [
        ({"way": "plain barred", "said": ""}, "2 runs of 2 squares (across) between the bars, and 1 clues of 2"),
        ({"across": ("2", "2", "2", "3", "3", "5")}, "2 runs of 2 squares (across) between the bars, and 3 clues of 2"),
        ({"across": ("2", "2", "3", "3", "5")}, "as many clues of two letters as runs"),
        ({"across": ("2", "3", "5")}, "2 runs of 3 squares (across) between the bars, and 1 clues of 3"),
        ({"across": ("2", None, "3", "5")}, "have no count"),
    ]:
        assert why in open_grid.faults(listed(**change))[0]


def test_the_words_have_to_be_the_preambles_and_go_with_the_bars():
    puzzle = listed()
    assert "has not the words" in open_grid.faults({**puzzle, "preamble": "Another."})[0]
    assert "whose bars mark every light" in open_grid.faults({**puzzle, "openGrid": {"way": "plain", "spareTwos": SAID}})[0]
    assert open_grid.faults({**puzzle, "openGrid": {"way": "string", "barred": True}}) == ["openGrid string: takes no `barred`"]
    assert "no way an open grid is read" in refused(lambda: open_grid.typed_way("plain spare-twos"))


def test_a_text_cites_the_lights_of_a_grid_that_wraps_and_the_file_does_not_say_where_the_numbers_begin():
    puzzle = told()
    assert open_grid.faults(puzzle) == []
    assert puzzle["openGrid"] == {"way": "either", "wraps": True, "barred": True} and puzzle["runningClues"] is True
    assert not any(map(any, puzzle["squareLabels"])) and "firstSquare" not in str(puzzle)
    runs, rings = barred_lights.runs(puzzle)
    assert not rings and [(1, 1), (2, 1), (3, 1), (4, 1), (0, 1)] in runs["across"]
    assert [(1, 3), (1, 4), (1, 0), (1, 1)] in runs["down"]
    assert "a square that is yours to find" in solve_packet.open_way(puzzle)
    assert open_grid.faults(filled(puzzle, ["AAAAA"] * 5)) == []
    assert "as one answer" in open_grid.faults(filled(puzzle, ["AAAAA"] * 3 + ["AAAAB", "AAAAA"]))[0]


def test_a_text_that_does_not_fit_the_bars_from_one_square_alone_is_refused():
    for was, now, why in [
        ("1 (4)", "1 (5)", "from no first square"), ("7 (3) had", "", "cites no light of 1 runs"), ("(=2A)", "(=8A)", "from no first square"),
        ("(=2A)", "(=2)", "from no first square"), (STORY, "1 (4)", "from 2 squares"), (STORY, "Nothing.", "cites no light")]:
        assert why in open_grid.faults(told(STORY.replace(was, now)))[0]


def test_both_ends_of_a_row_agree_and_a_light_has_a_first_square():
    assert "column 4" in refused(lambda: told(edged=["...b..", *EDGED[1:]]))
    assert "no bar anywhere along row 1" in open_grid.faults(told(edged=["......"] * 6))[0]


if __name__ == "__main__":
    _calls.run(globals())
