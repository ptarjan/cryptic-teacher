# A pair number typed into a label, "(1, 1)" at 1 across, is stripped and is no linked clue: no group of one light.
#
#     python3 tests/test_pair_number_label.py
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


def test_a_pair_number_label_links_nothing():
    reading = {"clues": {}}
    laid = typed.listener_reading(reading, {"1-across": ("(1, 1) Scattered those seeds", "8")}, set())["clues"]
    assert laid["1-across"] == {"text": "Scattered those seeds", "enumeration": "8"}


if __name__ == "__main__":
    _calls.run(globals())
