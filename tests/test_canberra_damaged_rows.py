#!/usr/bin/env python3
# A Canberra page whose ink hides a clue's first letter: its two damagedClues rows agree and mark the loss.
#
#     python3 tests/test_canberra_damaged_rows.py
"""seen_shapes reads a canberra page's damagedClues rows as any page's, and damaged_print.lay marks the clue."""
import _calls
import _path  # puts tools/ on sys.path
import damaged_print
import file_typed_pages as ft


def test_two_rows_lay_the_lost_letter():
    values, why = ft.shape_values(ft.seen_shapes()["canberra-870601"])
    assert why is None
    text = damaged_print.MARK + "at on a rasher of bacon"
    puzzle = {"entries": [{"id": "18-across", "number": 18, "direction": "across", "clue": {"text": text}},
                          {"id": "25-across", "number": 25, "direction": "across",
                           "clue": {"text": damaged_print.MARK + "ool died at the foot of cape"}}]}
    assert damaged_print.lay(puzzle, values["damagedClues"]) is None
    assert puzzle["entries"][0]["clue"]["damaged"] == [{"lost": 1}]


if __name__ == "__main__":
    _calls.run(globals())
