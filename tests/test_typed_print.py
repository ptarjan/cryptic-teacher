#!/usr/bin/env python3
# tests/test_typed_print.py: a clue is taken as the page prints it: a brace of the print's own, a count set before the counts
# of the lights it cites, and Greek with the accents most readers saw.
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_held_copies
import file_typed_pages as ft
import typed_forms


def typed(line):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "listener-0.txt")
        path.write_text(line, encoding="utf-8")
        return next(iter(file_held_copies.typed_clues([path])[0].values()))


def test_a_lone_closing_brace_is_print_and_a_gap_is_not():
    assert not ft.UNREAD.search("Q erkqoj rlmoq } q pruw")
    assert all(ft.UNREAD.search(t) for t in ("Cold {?} dish", "{word} left", "word} left", "left {", "Dish [?]"))


def test_the_count_before_cited_lights_stays_in_the_words():
    said = "THEME-WORD A (4). Variations: 9D (9) and 16A (6)"
    assert typed(f"A 25 {said}") == (said, None)
    plain, _, italics = typed_forms.notation("THEME-WORD A (4). _Variations:_ 9D (9) and 16A (6)", False)
    assert typed_forms.placed_italics(plain, italics) == [{"at": said.index("V"), "length": len("Variations")}]
    assert typed("A 25 Fish from 16A (6)") == ("Fish from 16A", "6")
    assert typed("A 25 Old king (once). Bird (6)") == ("Old king (once). Bird", "6")


def test_greek_takes_the_accents_most_readers_saw():
    readings = {"a": {"19-down": ("πέτρινα.", None)}, "b": {"19-down": ("πετρινα.", None)}}
    looks = {"look": {"19-down": ("πετρινα.", None)}}
    assert ft.settled(readings, looks=looks)[0]["19-down"][0] == "πετρινα."
    assert ft.settled({**readings, "b": readings["a"]}, looks=looks)[0]["19-down"][0] == "πέτρινα."


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
