"""Clues that name squares by the numbers printed in them, and letters that name more lights than one (tools/numbered_squares.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lettered
import numbered_squares as ns
import unclued_counts
from reconstruct_grid import light_cells

ENDS = ("There are two four-letter word squares. The position of a word, or of a diagonal, in the diagram is indicated by two numbers (showing the beginning and the end "
        "of the word or diagonal) separated by a hyphen.")
SINGLE = "The diagram represents a single word square. a clue is given for the squares numbered 3, 2 and 1."
OPENING = "Their names may then be put in the appropriate squares as indicated by the preceding numerals."
BLOCKS = "There are four three-letter word squares in the puzzle. The clues give six letters from each word square."
EACH_WAY = "Each clue is actually an across clue and a down clue side by side, in either order."


def built(rows):
    return {"entries": [{"number": n, "direction": way, "position": {"x": cells[0][1], "y": cells[0][0]}, "length": len(cells),
                         "clue": {"text": ""}, "solution": None} for (n, way), cells in light_cells(rows).items()]}


def line(label, text="Words", **more):
    return {"label": label, "clue": {"text": text}, **more}


def test_which_page_a_preamble_is_of():
    assert [ns.said(t) for t in (ENDS, SINGLE, OPENING, BLOCKS, "", None)] == ["ends", "single", "opening", None, None, None]


def test_squares_whose_numbers_open_a_clue():
    rows, numbers = ["...", ".#.", "..."], {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (1, 2): 5, (2, 0): 6, (2, 1): 7, (2, 2): 8}
    lines = [line("No. 1 Horizontal"), line(None, "8 2 5. A poet.")]
    puzzle, why = ns.puzzle_of(built(rows), rows, lines, numbers, OPENING)
    assert why is None
    assert puzzle["offGrid"][0]["lights"] == [["1-across"]]
    assert puzzle["offGrid"][1]["cells"] == [{"x": 2, "y": 2}, {"x": 1, "y": 0}, {"x": 2, "y": 1}]
    assert {(e["number"], e["direction"]): e["clue"] for e in puzzle["entries"]} == {
        (1, "across"): {"lines": [1]}, (6, "across"): {"lines": []}, (1, "down"): {"lines": []}, (3, "down"): {"lines": []}}
    assert ns.puzzle_of(built(rows), rows, [line("No. 2 Horizontal")], numbers, OPENING)[1]      # no light starts at 2


def boxes():
    rows = ["..r...", "..r...", "bb+bbb", "..r...", "..r...", "..r..."]
    return [row for row in rows], {(0, 0): "A", (0, 3): "B", (3, 0): "C", (3, 3): "D"}


def test_a_clue_to_each_lettered_word_square():
    rows, letters = boxes()
    puzzle, why = ns.blocks_of(built(rows), rows, [line(x) for x in "abcd"], letters, BLOCKS)
    assert why is None and ns.by_letters(BLOCKS) is ns.blocks_of
    assert [p["name"] for p in puzzle["numberedParts"]] == list("ABCD") and all(item["noAnswer"] for item in puzzle["offGrid"])
    assert {e["label"] for e in puzzle["entries"]} >= {"A: row 1", "D: column 3"}
    assert ns.blocks_of(built(rows), rows, [line(x) for x in "abcc"], letters, BLOCKS)[1]
    moved = {**{k: v for k, v in letters.items() if v != "D"}, (3, 4): "D"}
    assert ns.blocks_of(built(rows), rows, [line(x) for x in "abcd"], moved, BLOCKS)[1]


def test_a_letter_of_one_light_each_way():
    rows, letters = ["...", ".#.", "..."], {(0, 0): "A", (0, 2): "B", (2, 0): "B"}
    puzzle, why = ns.by_letters(EACH_WAY)(built(rows), rows, [line("a"), line("b")], letters, EACH_WAY)
    assert why is None and puzzle["repeatedLetters"] == ["B"]
    assert [item["lights"] for item in puzzle["offGrid"]] == [[["1-across"], ["1-down"]], [["3-across"], ["2-down"]]]
    lights = [(way, cells) for (_, way), cells in light_cells(rows).items()]
    page = {**puzzle, "preamble": EACH_WAY}
    assert lettered.repeat_faults(page, ["B"], lights) == []
    assert lettered.repeat_faults({**page, "preamble": ""}, ["B"], lights)       # only the preamble makes them one each way
    assert ns.each_way_of(built(rows), rows, [line("a"), line("b")], {(0, 0): "A", (0, 2): "B", (2, 0): "C"}, EACH_WAY)[1]


def test_a_single_word_square_has_a_clue_to_each_word():
    rows, numbers = ["...", "...", "..."], {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5}
    lines = [line("1A", "= X = 1D", ), line("4A", "= Y = 2D"), line("5A", "= Z = 3D"), line("3-2-1", "= 7")]
    puzzle, why = ns.puzzle_of(built(rows), rows, lines, numbers, SINGLE)
    assert why is None and [bool(item.get("bothWays")) for item in puzzle["offGrid"]] == [True, True, True, False]
    assert puzzle["offGrid"][3]["cells"] == [{"x": 2, "y": 0}, {"x": 1, "y": 0}, {"x": 0, "y": 0}]
    assert ns.puzzle_of(built(rows), rows, lines[1:], numbers, SINGLE)[1]
    assert unclued_counts.SINGLE_SQUARE.search(SINGLE)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
