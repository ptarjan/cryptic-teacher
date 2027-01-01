"""An `openGrid` page that prints its bars and no number (tools/barred_lights.py): a list with fewer clues of two letters than the grid
has runs of two, and a grid that wraps both ways, whose running text cites its lights by numbers from a square the solver finds."""
import copy
from unittest import mock

import _calls
import _path  # puts tools/ on sys.path
import barred_lights
import file_typed_pages as typed
import open_grid
import solve_packet
import source_rows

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
# numbered from the corner in the third column of the third row
STORY = ("In 2 (4) I met 1A (4) and 1D (3), who sold 3 (3) men 4A (=1A) or 4D (4). By 8 (4) the 6 (2) of 5 (3) had 7A (5), "
         "7D (2), 9 (2) and 10 (5); 4A (4) again.")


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


def test_a_silent_page_has_true_for_the_words_and_a_misprinted_count_is_read_by_its_row():
    puzzle = listed(said="")
    assert puzzle["openGrid"]["spareTwos"] is True and open_grid.faults({**puzzle, "preamble": "Another."}) == []
    wrong = {**listed(across=("2", "3", "4", "5"), said=""), "id": "listener-9002"}
    assert "2 runs of 3 squares (across) between the bars, and 1 clues of 3" in open_grid.faults(wrong)[0]
    with mock.patch.dict(source_rows.PRINTED_COUNT_WRONG, {("listener-9002", "3-offgrid"): ["4", "3", "a test's row"]}):
        assert open_grid.faults(wrong) == [] and wrong["offGrid"][2]["clue"]["enumeration"] == "4"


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
    assert "a corner that is yours to find" in solve_packet.open_way(puzzle)
    assert open_grid.faults(filled(puzzle, ["AAAAA"] * 5)) == []
    assert "as one answer" in open_grid.faults(filled(puzzle, ["AAAAA"] * 3 + ["AAAAB", "AAAAA"]))[0]


def test_a_light_that_goes_over_the_edge_is_numbered_in_the_row_it_begins_in():
    puzzle = told()
    at = barred_lights.numbered(puzzle, barred_lights.runs(puzzle)[0], (2, 2))
    firsts = [next(iter(at[n].values()))[0] for n in sorted(at)]
    assert firsts == sorted(firsts, key=lambda sq: ((sq[1] - 2) % 5, (sq[0] - 2) % 5))
    assert any(a[1] == b[1] and a[0] > b[0] for a, b in zip(firsts, firsts[1:]))


def test_a_text_that_does_not_fit_the_bars_from_one_corner_alone_is_refused():
    for was, now, why in [
        ("2 (4)", "2 (5)", "from no first corner"), ("5 (3) had", "", "cites no light of 1 runs"), ("(=1A)", "(=7A)", "from no first corner"),
        ("(=1A)", "(=1)", "from no first corner"), (STORY, "2 (4)", "corners, where one"), (STORY, "Nothing.", "cites no light")]:
        assert why in open_grid.faults(told(STORY.replace(was, now)))[0]


def marked_story(text="In 1 (4) I met 2R (3) at 1DR (4).", preamble="The lights not clued in the tale are places. R. = reversed.", **marks):
    puzzle = told()
    lights = barred_lights.runs(puzzle)[0]
    both = next(run[0] for run in lights["across"] if len(run) == 4 and any(d[0] == run[0] and len(d) == 4 for d in lights["down"]))
    down = next(run[0] for run in lights["down"] if len(run) == 3 and run[0] not in {a[0] for a in lights["across"]})
    at = {"1": both, "2": down, **marks}
    return {**puzzle, "preamble": preamble, "marked": [{"x": x, "y": y, "text": n} for n, (x, y) in at.items()],
            "offGrid": [{"noAnswer": True, "clue": {"text": text}}]}


def test_a_text_that_cites_the_printed_numbers_is_held_to_them():
    good = marked_story("In 1A (4) I met 2R (3) at 1DR (4).")
    assert open_grid.faults(good) == []
    assert "printed in the diagram" in solve_packet.open_way(good) and "yours to find" not in solve_packet.open_way(good)
    assert open_grid.faults(marked_story("In 1A (2-2) I met '2-2 (3-3)!' at 1D (4).")) == []   # hyphened, and said twice over
    assert "1 of the 3 lights" in open_grid.faults(marked_story("In 1A (2-3) I met 2 (3) at 1D (4)."))[0]
    for wrong, why in [
        (marked_story("In 1A (4) I met 2R (4)."), "1 of the 2 lights the text cites do not fit"),
        (marked_story(), "1 of the 3 lights"),   # 1 is two lights, and the cite does not say which
        (marked_story("In 1A (4) I stayed."), "cites no light at 2"),
        (marked_story("In 1A (4) I met 2R (3).", "R. = reversed."), "the preamble does not say so"),
        (marked_story("In 1A (4) I met 2R (3).", "The lights not clued in the tale are places."), "1 of the 2 lights"),
    ]:
        assert why in open_grid.faults(wrong)[0]


def test_both_ends_of_a_row_agree_and_a_light_has_a_first_square():
    assert "column 4" in refused(lambda: told(edged=["...b..", *EDGED[1:]]))
    assert "no bar anywhere along row 1" in open_grid.faults(told(edged=["......"] * 6))[0]


def test_a_square_alone_both_ways_is_a_light_only_the_way_a_label_names():
    puzzle = {"dimensions": {"cols": 3, "rows": 1}, "openGrid": {"way": "spans"},
              "entries": [{"position": {"x": 0, "y": 0}, "direction": "across", "length": 3}]}
    assert barred_lights.span_numbered(puzzle, ["r.."], {(1, "across"): True, (2, "across"): False}, {}) == {
        (1, "across"): [(0, 0)], (2, "across"): [(1, 0), (2, 0)]}


if __name__ == "__main__":
    _calls.run(globals())
