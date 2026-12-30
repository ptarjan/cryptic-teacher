import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages as typed

CELLS = {"33-across": 4, "29-across": 2, "29-down": 3}


def test_the_tail_is_the_light_that_points_back():
    clues = {"33-across": ("(33, 29) The origin of this race is unknown.", None), "29-down": ("See 33.", None)}
    assert typed.resolved_tails("33-across", clues, CELLS) == ["29-down"]
    assert typed.unlisted_tails("33-across", clues, CELLS) == ["29-down"]


if __name__ == "__main__":
    _calls.run(globals())
