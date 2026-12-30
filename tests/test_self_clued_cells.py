# The typed Listener judge takes the lights' lengths from the joined puzzle: its own `cells` exists only for a grid typed
# with printed numbers, and every other page crashed there.
#
#     python3 tests/test_self_clued_cells.py

import sys
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / "tools/file_typed_pages.py").read_text()


def test_the_judge_does_not_read_cells_it_may_not_have():
    call = SOURCE[SOURCE.index('named = self_clued({held_copies.light_of(e)'):][:300]
    assert 'e["length"] for e in puzzle["entries"]' in call and ", cells)" not in call


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
