#!/usr/bin/env python3
"""The mark a page prints at each clue's number to say of what type it is (`clue.typeMark`): the preamble names it, and
every clue with words has one or none has."""
import _calls
import _path  # puts tools/ on sys.path
import puzzle_integrity

PREAMBLE = "Clues are of three types: Normal (N), Misprints (M) and Right and Left (RL)."


def puzzle(*marks, preamble=PREAMBLE, line=None):
    clues = [{"text": "A clue", **({"typeMark": m} if m else {})} for m in marks]
    return {"id": "azed-9999", "preamble": preamble,
            "entries": [{"number": n, "direction": "across", "clue": c} for n, c in enumerate(clues, 1)]
            + [{"number": 9, "direction": "down", "clue": {"lines": [1]}}],
            "offGrid": [{"label": "9", "clue": {"text": "A line", **({"typeMark": line} if line else {})}}]}


def faults(p):
    flags = []
    puzzle_integrity.check_type_marks(p, flags)
    return [why for _, _, why in flags]


def test_every_clue_marked_or_none():
    assert faults(puzzle("N", "M", line="RL")) == []
    assert faults(puzzle(None, None)) == []
    assert faults(puzzle("N", None, line="RL")) == ["2-across: no typeMark, though 1-across has one"]
    assert faults(puzzle("N", "M")) == ["clue line 1: no typeMark, though 1-across has one"]


def test_the_preamble_names_it():
    assert faults(puzzle("N", "WN", line="RL")) == ["2-across: typeMark WN, which the preamble does not name"]
    assert len(faults(puzzle("N", "M", line="RL", preamble=None))) == 3


if __name__ == "__main__":
    _calls.run(globals())
