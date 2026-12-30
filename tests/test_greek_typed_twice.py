import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages as typed


def test_greek_two_readers_typed_is_kept_as_printed():
    laid = {"31-down": {"text": "ἐν hardly τις"}}
    typed.greek_alike(laid, {"a": {"31-down": ("ἐν hardly τις", None)}, "b": {"31-down": ("ἑν hardly", None)}})
    assert laid["31-down"]["asPrinted"] == ["ἐν"]


if __name__ == "__main__":
    _calls.run(globals())
