import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages as typed


def test_greek_two_readers_typed_is_kept_as_printed():
    laid = {"31-down": {"text": "ἐν hardly τις"}}
    typed.greek_alike(laid, {"a": {"31-down": ("ἐν hardly τις", None)}, "b": {"31-down": ("ἑν hardly", None)}})
    assert laid["31-down"]["asPrinted"] == ["ἐν"]


def test_a_page_of_loose_clues_alone_has_no_reading():
    laid = {"1-down": {"text": "\u1f10\u03bd"}}
    typed.greek_alike(laid, {})
    assert laid == {"1-down": {"text": "\u1f10\u03bd"}}


if __name__ == "__main__":
    _calls.run(globals())
