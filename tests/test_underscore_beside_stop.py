import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages as typed


def test_an_underscore_on_either_side_of_a_stop_is_one_print():
    assert typed.underscores_in("see _Phrase & Fable._") == typed.underscores_in("see _Phrase & Fable_.")


if __name__ == "__main__":
    _calls.run(globals())
