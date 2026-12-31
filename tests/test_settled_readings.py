"""tools/settled_grid.py: a grid two readers drew alike stands by that, with a few counts the paper slipped on, or none, or
lights its preamble accounts for; one whose counts or clues say the grid is wrong does not. Every grid here is made up."""
import _path  # puts tools/ on sys.path

import functools
import tempfile
from pathlib import Path

import file_typed_pages as typed
import settled_grid as sg

ROWS = ["....b.+..b..", "....b....+r.", "rrrrb....b..", "...bbrrr.b.b", "rrrrb.b..bb.", "..b.++bb.b..",
        ".bb..+rb....", "b.b....++rr.", "..brrr.b....", "..b....+rrr.", "rrb..b.b....", "....r......."]
CLUES = {k: ("a clue", str(len(cells))) for k, cells in sg.lights_named(ROWS, {}).items()}
TOLD = "1 down is an extract from the verse."


def settled(clues, preamble="", rows=ROWS, alike=True, **line):
    """What `checked` makes of `rows` that two readers drew alike (or, not `alike`, that the counts alone settle): the counts
    off their lights, or why it is refused."""
    with tempfile.TemporaryDirectory() as tmp:
        for name in "ab":
            Path(tmp, f"{name}.grid").write_text("\n".join(rows) + "\n")
        how = {"method": "readings", "files": ["a.grid", "b.grid"]} if alike else {"method": "counts"}
        got, why = sg.checked({"id": "listener-1", "rows": rows, "by": "one", "evidence": ["seen"], "folder": Path(tmp), **how, **line},
                              [clues, dict(clues)], (), preamble, typed.further_lights,
                              functools.partial(typed.unsaid, preamble))
    return why or got["off"]


def without(*lights):
    return {k: v for k, v in CLUES.items() if k not in lights}


def test_a_few_counts_off_are_the_papers():
    first, other = "1-across", next(k for k in CLUES if k.endswith("down"))
    slips = {**CLUES, first: ("a clue", "9"), other: ("a clue", "2")}
    assert settled(slips) == {k: len(sg.lights_named(ROWS, {})[k]) for k in (first, other)}
    assert "does not fill" in settled(slips, alike=False)
    many = {k: (text, str(int(n) + (i % 4 == 0))) for i, (k, (text, n)) in enumerate(CLUES.items())}
    assert "does not fill" in settled(many)  # so many are the grid's


def test_a_list_with_no_counts():
    bare = {k: ("a clue", None) for k in CLUES}
    assert settled(bare) == {} and "print no count" in settled(bare, alike=False)


def test_a_light_with_no_clue_wants_the_preambles_word():
    assert "no clue is typed" in settled(without("1-down"))
    assert settled(without("1-down"), TOLD) == {} == settled(without("1-down"), TOLD, alike=False)
    assert "['1-down']" in settled(without("1-down"), TOLD.replace("1 down", "2 down"))
    assert "['1-down']" in settled(without("1-down"), "1 down is long.")
    gone = list(CLUES)[:6]
    assert settled(without(*gone), "The six unclued lights are kings.", alike=False) == {}
    assert "no clue is typed" in settled(without(*gone), "The seven unclued lights are kings.", alike=False)
    assert typed.accounts_for(TOLD, ["1-down"], CLUES) and not typed.accounts_for(TOLD, ["1-down", "2-down"], CLUES)


def test_a_page_that_clues_its_columns_alone():
    rows = ["#...#", "bbbbb", ".....", "#...#"]
    numbers = [[1, 0, 1], [2, 0, 2], [3, 0, 3], [4, 2, 1], [5, 2, 2], [6, 2, 3]]
    clues = {"1-down": ("(1, 2) Two forwards", "2,2"), **{f"{n}-down": ("Back", "2") for n in (3, 4, 5, 6)}}
    assert settled(clues, rows=rows, numbers=numbers) == {}
    del clues["6-down"]
    assert "['6-down']" in settled(clues, rows=rows, numbers=numbers)


def test_an_answer_in_two_parts_the_first_of_one_square():
    rows, numbers = ["r...", "....", "...."], [[1, 0, 0], [2, 0, 1], [3, 0, 2], [4, 0, 3], [5, 1, 0], [6, 2, 0]]
    clues = {**{f"{n}-across": ("Row", "4") for n in (1, 5, 6)}, **{f"{n}-down": ("Column", "3") for n in range(1, 5)}}
    assert settled(clues, rows=rows, numbers=numbers) == {}
    assert "do not stand" in settled({**clues, "1-across": ("Row", "4")}, rows=["....", "....", "...."], numbers=[*numbers, [7, 1, 1]])


def test_a_settled_shape_that_is_no_rectangle_leaves_the_paper_round_it_blank():
    flask = ["##.##", "#...#", ".....", "..#..", "....."]
    assert typed.outline_unheld(flask).startswith("held: outline")
    assert typed.outside(flask) == ["oo.oo", "o...o", ".....", ".....", "....."]  # the black square inside it stays
    assert typed.outline_unheld(flask, typed.outside(flask)) is None


def test_a_number_called_lone_is_handed_to_the_filer():
    rows, numbers = ["r...", "....", "...."], [[1, 0, 0], [2, 0, 1], [3, 0, 2], [4, 0, 3], [5, 1, 0], [6, 2, 0], [7, 1, 1]]
    clues = {**{f"{n}-across": ("Row", "4") for n in (1, 5, 6)}, **{f"{n}-down": ("Column", "3") for n in range(1, 5)}}
    with tempfile.TemporaryDirectory() as tmp:
        for name in "ab":
            Path(tmp, f"{name}.grid").write_text("\n".join(rows) + "\n")
        got, why = sg.checked({"id": "listener-1", "rows": rows, "numbers": numbers, "lone": [7], "by": "one", "evidence": ["seen"],
                               "folder": Path(tmp), "method": "readings", "files": ["a.grid", "b.grid"]},
                              [clues, dict(clues)])
    assert not why and got["lone"] == {7}, why


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
