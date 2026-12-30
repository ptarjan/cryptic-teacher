import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import enumeration


def test_bracketed_number_after_see_is_a_pointer():
    assert enumeration.disagrees({"text": "See (41)."}, {2}) is None
    assert enumeration.disagrees({"text": "A long walk (41)."}, {2}) == "41"


if __name__ == "__main__":
    _calls.run(globals())
