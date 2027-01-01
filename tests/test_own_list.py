#!/usr/bin/env python3
# A page whose clues name no light is an open grid from its own words, where its clues, squares and numbers make one total (own_list).
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import file_typed_pages as ft
import unclued_counts

GIVEN = ("The given square, when correctly supplied with the numbers 1 to 4, some of which are already in place, is a magic one.",
         "correctly supplied with the numbers 1 to 4, some of which are already in place")
EACH = ("One letter from the missing word in each clue must be transferred to one of the blank squares; the two numbered squares "
        "correspond to clues of the same number.")
PAIRS = "The puzzle explains in what form the names to which the clues lead are to be inserted into the diagram."


def line(text, label=None, **more):
    return {**more, **({"label": label} if label else {}), "clue": {"text": text}}


def test_the_page_s_own_total_bears_the_list_out():
    lines = [line("One", heading="Row A"), line("Two", heading="Row B")]
    assert ft.own_list(GIVEN[0], lines, ["..", ".."], {(0, 0): 3, (1, 1): 1}) == (GIVEN[1], "own-names")
    assert ft.own_list(GIVEN[0], lines[:1], ["..", ".."], {(0, 0): 3, (1, 1): 1}) is None            # a clue short
    assert ft.own_list(GIVEN[0], lines, ["..", ".."], {(0, 0): 3, (1, 1): 3}) is None                 # one number twice
    assert ft.own_list(GIVEN[0], lines, ["..", ".."], {(0, 0): 3, (1, 1): 9}) is None                 # one past the last
    assert ft.own_list(GIVEN[0], lines, ["...", "..."], {(0, 0): 3, (1, 1): 1}) is None               # another grid
    assert ft.own_list("Solve it.", lines, ["..", ".."], {(0, 0): 3, (1, 1): 1}) is None

    lines = [line("a", "1"), line("b", "2"), line("c", "3")]
    assert ft.own_list(EACH, lines, ["..", "#."], {(0, 1): 2, (1, 1): 1})[1] == "own-names"
    assert ft.own_list(EACH, lines, ["..", ".."], {(0, 1): 2, (1, 1): 1}) is None                     # a square with no clue
    assert ft.own_list(EACH, lines, ["..", "#."], {(0, 1): 2}) is None                                # the preamble says two
    assert ft.own_list(EACH, lines, ["..", "#."], {(0, 1): 2, (1, 0): 1}) is None                     # printed in a black square
    assert ft.own_list(EACH, [lines[0], lines[2], lines[1]], ["..", "#."], {(0, 1): 2, (1, 1): 1}) is None

    grid, numbers = ["..", ".."], {(0, 0): 1, (0, 1): 2, (1, 0): 3, (1, 1): 4}
    lines = [line("a", "1, 2"), line("b", "3, 4"), line("c", "1, 3"), line("d", "2, 4")]
    assert ft.own_list(PAIRS, lines, grid, numbers)[1] == "own-names"
    assert ft.own_list(PAIRS, [*lines[:3], line("d", "2, 3")], grid, numbers) is None                 # 3 named three times
    assert ft.own_list(PAIRS, lines[:3], grid, numbers) is None
    assert ft.own_list(PAIRS, lines, grid, {**numbers, (1, 1): 5}) is None


def test_ways_of_typing_one_list_are_made_one():
    want = [line("a tree", "1, 2"), line("a fish", "3, 4")]
    settle = lambda **said: ft.settle_lines(copy.deepcopy(said))
    assert settle(a=want, b=[line("1, 2 a tree"), line("3, 4 a fish")]) == (want, None)
    assert settle(a=want, b=[line("1, 2 a tree"), line("3, 5 a fish")])[0] is None                    # another number
    assert settle(a=[line("x", heading="CLUES")], b=[line("x")]) == ([line("x")], None)
    assert settle(a=[line("x", heading="CLUES: Upper")], b=[line("x", heading="Upper")]) == ([line("x", heading="Upper")], None)
    assert settle(a=[line("x", heading="Upper")], b=[line("x")])[0] is None
    assert settle(a=[line("left in / the street")], b=[line("left in the street")]) == ([line("left in the street")], None)
    assert settle(a=[line("left in / a street")], b=[line("left in the street")])[0] is None
    split, whole = [line("when fates turned,"), line("a man's age"), line("z")], [line("when fates turned, a man's age"), line("z")]
    assert settle(a=split, b=whole, c=whole) == (whole, None)
    assert settle(a=split, b=whole)[0] is None                                                        # one against one


def test_a_ladder_whose_rungs_name_their_lights_in_brackets():
    said = "Each rung has five of its letters in common with the next."
    lines = [line("(1) 18d", noAnswer=True), line("Prize goat.", "(2)", notEntered=True), line("How he wished.", "(3) 26a"),
             line("50A was his child.", "(4)", notEntered=True)]
    assert unclued_counts.ladder_of(said) == (6, False)
    assert unclued_counts.ladder_misfit(said, lines, [6, 6]) is None
    assert unclued_counts.ladder_unplaced(said, lines, {(18, "down"), (26, "across")}) is None
    assert unclued_counts.ladder_unplaced(said, lines, {(18, "down"), (50, "across")})
    assert unclued_counts.ladder_misfit(said, lines, [6, 6, 6]) and unclued_counts.ladder_misfit(said, lines, [6, 5])


if __name__ == "__main__":
    _calls.run(globals())
