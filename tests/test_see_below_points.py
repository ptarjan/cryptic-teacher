import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages as typed

CLUES = {"33-down": ("A batman.", None), "35-down": ("See below.", None), "37-down": ("(37, 35) presso stridere —.", None),
         "39-down": ("See 6", None)}


def test_see_below_points_at_the_next_clue_of_its_list():
    assert typed.points_at("35-down", "37-down", CLUES)
    assert typed.points_at("39-down", "6-down", CLUES)


def test_see_below_points_at_no_other():
    assert not typed.points_at("35-down", "33-down", CLUES)
    assert not typed.points_at("33-down", "37-down", CLUES)


if __name__ == "__main__":
    _calls.run(globals())
