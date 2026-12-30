"""file_typed_pages: a stored link to a light the grid lacks."""
import _path  # puts tools/ on sys.path

import _calls
import file_typed_pages as typed


def test_stored_link_to_no_light_is_dropped():
    reading = {"clues": {"27-across": {"text": "Follows on", "group": ["27-across", "33-across"]}}}
    clues = {"27-across": ("(27, 33) Follows on", "9")}
    cells = {"27-across": 5, "33-down": 4}
    laid = typed.listener_reading(reading, clues, set(), cells)["clues"]
    assert laid["27-across"]["group"] == ["27-across", "33-down"]


if __name__ == "__main__":
    _calls.run(globals())
