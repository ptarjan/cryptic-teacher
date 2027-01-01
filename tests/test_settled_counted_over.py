"""A grid two readers drew alike is tried by the counts of the lights not typed as over their squares (shared letters)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import _calls
import full_squares
import settled_grid

LIGHTS = {"1-across": [(0, 0), (0, 1), (0, 2)], "2-across": [(1, 0), (1, 1), (1, 2)]}
LISTS = [{"1-across": ("one (3)", 3), "2-across": ("two (6)", 6)}] * 2


def test_counted_over_light_holds_no_bar():
    assert settled_grid.by_counts(LIGHTS, LISTS, misprinted={})
    assert settled_grid.by_counts(LIGHTS, LISTS, misprinted={}, over=("2-across",)) is None


def test_the_other_lights_are_still_held():
    assert settled_grid.by_counts(LIGHTS, [{**LISTS[0], "1-across": ("one (4)", 4)}, LISTS[0]], misprinted={}, over=("2-across",))


def test_halves_said_of_the_word():
    assert full_squares.HALVED.search("Each answer is to be entered in half as many squares as the word contains letters")


if __name__ == "__main__":
    _calls.run(globals())
