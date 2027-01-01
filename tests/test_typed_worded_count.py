#!/usr/bin/env python3
"""A typed clue ending "(12, 2 words)" fills a light of 12: the Beelzebubs 490 504 576 578 980 failed on it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_held_copies as held

clue = {"1-across": ("Standard of reliability (12, 2 words)", None)}
assert held.misfit({"1-across": 12}, clue) is None
assert "count does not fit" in held.misfit({"1-across": 14}, clue)
assert "count does not fit" in held.misfit({"1-across": 12}, {"1-across": ("No count here", None)})
assert held.misfit({"1-across": 10}, {"1-across": ("Joined up (10, hyphen)", None)}) is None
assert [held.worded_total(t) for t in ("x (12, three words, one hyphen)", "x (8, two words)", "x (9)")] == [12, 8, None]
assert [held.worded_total(t) for t in ("x (8, two words, one hyphenated)", "x (9 \u2013 2 words)", "x (4-5)")] == [8, 9, None]
assert [held.worded_total(t) for t in ("x (6 hyphenated)", "x (10 hyphen)", "x hyphenated (6 hyphenates)")] == [6, 10, None]  # Mephisto 1833 prints no comma
pointed = ("x (12. Two words)", "x (9 Three words)", "x (7, two words.)", "x (10. Two words.)", "x (12. Two)")
assert [held.worded_total(t) for t in pointed] == [12, 9, 7, 10, None]
assert held.misfit({"1-across": 12}, {"1-across": ("Liquors (12. Two words)", None)}) is None
assert "count does not fit" in held.misfit({"1-across": 11}, {"1-across": ("Liquors (12. Two words)", None)})
print("ok")


def test_a_count_printed_inside_a_note_on_the_words():
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "telegraph-3070.txt"
        path.write_text("A 1 Work for a printer (two words\u2014 (4,7)\n"
                        "A 9 A belle (two words\u201411, 4)\n"
                        "D 2 A plain one (two words)\n", encoding="utf-8")
        clues, why = held.typed_clues([path])
    assert why is None
    text, count = clues["1-across"]
    assert count == "4,7" and text == "Work for a printer (two words)"
    assert held.misfit({"1-across": 11}, {"1-across": (text, count)}) is None
    assert clues["9-across"] == ("A belle (two words)", "11,4")
    assert clues["2-down"] == ("A plain one (two words)", None)


def test_a_words_note_with_its_count_set_any_way():
    import tempfile
    notes = {"(two words, 5, 4)": "5,4", "(two words 3, 4)": "3,4", "(two words\u20144 4)": "4,4",
             "(three words 3, 2, 5)": "3,2,5", "(4, 2, 4, three words)": "4,2,4", "(two words\u20145-4)": "5-4"}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "telegraph-3501.txt"
        path.write_text("".join(f"A {n} A body {note}\n" for n, note in enumerate(notes, 1)), encoding="utf-8")
        clues, why = held.typed_clues([path])
        path.write_text("A 1 A total (8, two words)\nA 2 No count (two words)\nA 3 No count (two words, 5)\n", encoding="utf-8")
        plain, _ = held.typed_clues([path])
    assert why is None
    assert [c for _, c in clues.values()] == list(notes.values())
    assert clues["3-across"][0] == "A body (two words)"  # the words stay, the figures are the count
    assert [c for _, c in plain.values()] == [None, None, None]


def test_a_bare_number_of_words_is_one_clue_in_either_spelling():
    import file_typed_pages as typed
    in_text, as_count = ("Walk on water? (two words)", None), ("Walk on water?", "two words")
    assert typed.one_spelling(as_count) == typed.one_spelling(in_text) == in_text
    assert typed.one_spelling(("Walk on water?", "9")) == ("Walk on water?", "9")
    counted = typed.one_spelling(("Set about", "5, two words"))
    assert counted == typed.one_spelling(("Set about (5, two words)", None)) == ("Set about (5, 2 words)", None)
    assert typed.word_count_as_printed(counted, [[("Set about", "5, two words")]]) == ("Set about (5, two words)", None)


def test_a_short_cross_reference_is_no_digit_slip():
    import ocr_clues
    assert ocr_clues.suspect("Men due to receive scheme for non-22dns") == []
    assert ocr_clues.suspect("Men due to receive scheme for no22n")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
