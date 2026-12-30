#!/usr/bin/env python3
# tests/test_told_second_number.py: a clue told as printed under another's number is no second clue of it; "37 D" is a light.
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_held_copies as held_copies
import file_typed_pages as typed


def test_a_told_number_settles_a_number_printed_twice():
    told = {"clueNumber": {"printed": "14-across", "light": "13-across", "readings": [["One charged", "5"], ["One charged", "5"]]}}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "listener-0.txt")
        path.write_text("A 14 One charged (5)\nA 14 Smelling of wine (9)\n", encoding="utf-8")
        assert held_copies.typed_twice(path) == ["14-across"]
        moved = typed.told_lines(told)
        assert held_copies.vanishing(path, moved) is None
        clues, _ = held_copies.typed_clues([path], moved)
        assert {k: v[0] for k, v in clues.items()} == {"13-across": "One charged", "14-across": "Smelling of wine"}
        path.write_text("A 14 One changed (5)\nA 14 Smelling of wine (9)\n", encoding="utf-8")
        assert held_copies.typed_twice(path, moved) == ["14-across"]


def test_a_light_spaced_from_its_letter_is_named():
    text = "Each pair of the unclued lights below forms a name: 41 Ac & 64 Ac; 37 D & 52 D; 44 Ac & 3 D."
    blank = {"41-across", "64-across", "37-down", "52-down", "44-across", "3-down"}
    lights = dict.fromkeys(blank | {"37-across", "1-down"}, 5)
    assert typed.accounts_for(text, blank, lights)
    assert not typed.accounts_for(text, blank | {"1-down"}, lights)
    assert typed.plain_lights("Clue 3 A word is missing") == "Clue 3 A word is missing"


if __name__ == "__main__":
    _calls.run(globals())
