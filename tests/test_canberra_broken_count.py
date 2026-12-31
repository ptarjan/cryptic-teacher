"""canberra-930308: 1 down's count is broken print, "({?})"; the grid the page's readers typed gives it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import file_typed_pages as typed_pages
import _calls


def test_a_wholly_lost_count_is_the_lights_squares_and_recorded():
    said = {"1-down": ("Duck away and complain ({?})", None)}
    damaged = {}
    assert typed_pages.rebuilt_counts({"typed": said}, {"1-down": 6}, damaged) == {"1-down": "6"}
    assert said["1-down"] == ("Duck away and complain", "6") and set(damaged) == {"1-down"}


if __name__ == "__main__":
    _calls.run(globals())
