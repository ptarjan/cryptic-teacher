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


if __name__ == "__main__":
    _calls.run(globals())
