import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages as typed
import puzzle_write


def test_a_row_adds_the_footnote_and_never_other_words():
    puzzle_write.PREAMBLE_ROWS["listener-0"] = {"preamble": "N.B.—Cases vary *End letter missing."}
    assert typed.footnoted("listener-0", "N.B.—Cases vary") == "N.B.—Cases vary *End letter missing."
    assert typed.footnoted("listener-0", "Other words") == "Other words"
    assert typed.footnoted("listener-1", "Other words") == "Other words"


if __name__ == "__main__":
    _calls.run(globals())
