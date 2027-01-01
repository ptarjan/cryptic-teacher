#!/usr/bin/env python3
# A typed page's grid stands against our reader's misread one (Telegraph 10206: read with black squares too many
# and no half-turn symmetry) when every light of the typed grid has a clue whose count fills it.
#
#     python3 tests/test_misread_grid.py
import os

import _calls
import _path  # puts tools/ on sys.path


os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import file_typed_pages as f

PRINTED = [".......#....##.", ".#.#.#.#.#.#.#.", "...............", ".#.#.#.#.#.#.#.", "....#.....#....",
           ".#.#.#.#.#.#.#.", ".......#.......", "##.#.#####.#.##", ".......#.......", ".#.#.#.#.#.#.#.",
           "....#.....#....", ".#.#.#.#.#.#.#.", "...............", ".#.#.#.#.#.#.#.", ".##....#......."]
MISREAD = [*PRINTED[:3], ".#.#.#.#.###.#.", "....#....##....", ".#.#.#.#.#.#.#.", ".......##......", *PRINTED[7:]]
CLUES = {light: ("words", str(cells)) for light, cells in f.lengths_of(PRINTED).items()}


def settled(ours, clues):
    return f.typed_grid(ours, {"one": PRINTED, "two": PRINTED}, clues)[0]


def test_clues_that_fill_every_light_outvote_a_misread_grid():
    assert f.misnumbered(MISREAD, CLUES) <= len(CLUES) // 2  # not taken for another puzzle's grid
    assert settled(MISREAD, CLUES) == PRINTED


def test_a_count_missing_or_off_leaves_it_held():
    assert settled(MISREAD, {**CLUES, "1-across": ("words", None)}) is None
    assert settled(MISREAD, {**CLUES, "1-across": ("words", "6")}) is None


def test_a_sound_grid_of_ours_far_from_the_typed_one_is_not_outvoted():
    ours = [r if y not in (3, 11) else ".#.###.#.###.#." for y, r in enumerate(PRINTED)]
    assert ours == [r[::-1] for r in ours[::-1]]
    assert settled(ours, CLUES) is None


# Sunday Times 1436: both top corners black, both bottom ones white; our reader took the worn one at r1c15 for white.
LOPSIDED = ["#.............#", ".#.#.#.#.#.#.#.", ".....#.....#...", ".#.#.#.#.#.#.#.", ".........#.....",
            ".#.#.###.#.#.#.", ".....#.........", ".#####.#.#####.", ".........#.....", ".#.#.#.###.#.#.",
            ".....#.........", ".#.#.#.#.#.#.#.", "...#.....#.....", ".#.#.#.#.#.#.#.", "..............."]
WORN = ["#..............", *LOPSIDED[1:]]
ITS_CLUES = {light: ("words", str(cells)) for light, cells in f.lengths_of(LOPSIDED).items()}


def by_three(ours, rows, clues, readers=("one", "two", "three")):
    return f.typed_grid(ours, {name: rows for name in readers}, clues)[0]


def test_three_readers_and_every_count_outvote_a_near_grid_without_symmetry():
    assert by_three(WORN, LOPSIDED, ITS_CLUES) == LOPSIDED


def test_two_readers_or_one_who_differs_do_not():
    assert by_three(WORN, LOPSIDED, ITS_CLUES, ("one", "two")) is None
    typed = {"one": LOPSIDED, "two": LOPSIDED, "three": LOPSIDED, "four": [*LOPSIDED[:-1], "#.............."]}
    assert f.typed_grid(WORN, typed, ITS_CLUES)[0] is None


def test_a_lopsided_grid_that_is_merely_plausible_stays_held():
    for light, (_, count) in ITS_CLUES.items():
        assert by_three(WORN, LOPSIDED, {**ITS_CLUES, light: ("words", None)}) is None, light  # a count not printed
        assert by_three(WORN, LOPSIDED, {**ITS_CLUES, light: ("words", str(int(count) + 1))}) is None, light
        assert by_three(WORN, LOPSIDED, {k: v for k, v in ITS_CLUES.items() if k != light}) is None, light
    assert by_three(WORN, LOPSIDED, {**ITS_CLUES, "29-across": ("words", "5")}) is None
    assert by_three(WORN, LOPSIDED, None) is None


def test_clues_that_fit_ours_keep_it_from_a_lopsided_typed_grid():
    fit_ours = {light: ("words", str(cells)) for light, cells in f.lengths_of(WORN).items()}
    assert by_three(WORN, LOPSIDED, fit_ours) is None


def test_ours_far_off_or_symmetric_is_not_outvoted_by_a_lopsided_grid():
    far = [WORN[0], ".#.#.#.#.#.###.", ".....#...#.#...", ".#.#.#.#.#.#.##", *WORN[4:]]
    assert by_three(far, LOPSIDED, ITS_CLUES) is None
    whole = ["..............." if y == 0 else r for y, r in enumerate(LOPSIDED)]
    assert whole == [r[::-1] for r in whole[::-1]]  # two squares off, and as symmetric as a grid should be
    assert by_three(whole, LOPSIDED, ITS_CLUES) is None


if __name__ == "__main__":
    _calls.run(globals())
