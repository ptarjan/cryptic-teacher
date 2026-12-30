import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import enumeration


def test_bracketed_number_after_see_is_a_pointer():
    assert enumeration.disagrees({"text": "See (41)."}, {2}) is None
    assert enumeration.disagrees({"text": "A long walk (41)."}, {2}) == "41"


def test_the_pointers_number_stays_on_its_words():
    clue = {"text": "See (41)."}
    assert enumeration.left_count(clue["text"], {2}) is None
    assert not enumeration.unsplit(clue, {2})
    assert enumeration.left_count("See (2).", {2}) == "See"
    assert enumeration.unsplit({"text": "See (2)."}, {2})


if __name__ == "__main__":
    _calls.run(globals())
