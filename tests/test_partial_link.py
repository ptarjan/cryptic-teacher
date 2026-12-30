"""A label's further lights are linked where our reading of the head holds only some of them."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages as ft


def test_a_partial_link_of_ours_does_not_stop_the_label():
    clues = {"42-across": ("(42, 43, 25U) Parting words (3 words).", None)}
    cells = {"42-across": 2, "43-across": 7, "25-down": 8}
    own = {"42-across": {"text": "", "group": ["42-across", "43-across"]}}
    laid = {"42-across": {"text": clues["42-across"][0], "enumeration": None}}
    ft.label_tails(laid, own, clues, cells)
    assert laid["42-across"]["group"] == ["42-across", "43-across", "25-down"]
    assert laid["42-across"]["text"].startswith("(42, 43, 25U)")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
