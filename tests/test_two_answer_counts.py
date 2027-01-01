"""A page whose clues each lead to two answers closes them with two counts, the light taking one: "(10; 10)", "(7:6)"."""
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import enumeration
import file_typed_pages as ft
import puzzle_integrity


def test_the_count_that_fills_the_light():
    assert enumeration.one_of_two("Battle alarm (5:6)", [6]) == 6
    assert enumeration.one_of_two("Country (4; 4)", [4]) == 4
    assert enumeration.one_of_two("Talk (5, 3: 5, 4).", [9]) == 9
    assert enumeration.one_of_two("Name (9-8)", [8]) == 8


def test_a_light_all_the_numbers_fill_has_one_count():
    assert enumeration.one_of_two("Name (9-8)", [17]) is None
    assert enumeration.one_of_two("Name (4, 4)", [8]) is None
    assert enumeration.one_of_two("Name (4; 5)", [7]) is None


def test_the_filed_clue_keeps_both_counts_printed():
    clue = {"text": "Hold a conversation (7:6)", "pairedCount": True}
    assert enumeration.two_answers_kept(clue, {6})
    assert not enumeration.two_answers_kept(clue, {13})


def laid(lines, note=""):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "canberra-000000.txt"
        path.write_text("".join(f"A {n} {words} ({count})\n" for n, words, count in lines), encoding="utf-8")
        if note:
            (Path(tmp) / "canberra-000000.note.txt").write_text(f"preamble: {note}\n", encoding="utf-8")
        clues = {f"{n}-across": (words, count.replace(" ", "")) for n, words, count in lines}
        return ft.two_answer_counts(clues, {light: 6 for light in clues}, [path])


def test_only_a_list_mostly_of_two_counts_is_read_so():
    two = [(n, f"Word {n}", "6; 7") for n in range(1, 7)]
    assert laid(two)["1-across"] == ("Word 1 (6; 7)", 6)
    assert laid(two[:2] + [(n, f"Word {n}", "6") for n in range(7, 14)]) == {}


def test_a_preamble_that_says_the_brackets_tell_needs_no_majority():
    two, one = [(n, f"Word {n}", "6; 7") for n in range(1, 6)], [(n, f"Word {n}", "6") for n in range(7, 14)]
    said = "A clue is two definitions or one. Numbers in brackets indicate which clues are which."
    assert sorted(laid(two + one, said)) == [f"{n}-across" for n in range(1, 6)]
    assert laid(two + one, "Numbers in brackets are word lengths.") == {}
    assert laid(two[:4] + one, said) == {}


def test_a_linked_answer_counted_in_its_two_lights_has_one_answer():
    """Times 2,482: "1, 3 P.M. (two words) (5, 8)", over five squares and eight, on a page mostly of such clues."""
    clues = {f"{n}-across": ("P.M.", "5,8") for n in range(1, 7)}
    lengths = {**{k: 5 for k in clues}, **{f"{n}-across": 8 for n in range(11, 17)}}
    linked = {f"{n}-across": [f"{n}-across", f"{n + 10}-across"] for n in range(1, 7)}
    assert len(ft.two_answer_counts(clues, lengths, [])) == 6
    assert ft.two_answer_counts(clues, lengths, [], linked) == {}


def test_a_count_printed_before_a_pointer_is_no_column_line():
    assert puzzle_integrity.counted_pointer("(4, 7) see introduction")
    assert not puzzle_integrity.counted_pointer("(4) and see the rest of the next column")


def test_or_offers_the_same_numbers_parted_two_ways():
    m = enumeration.ALTERNATIVE_COUNT.search("Suspend half of Rugby (5, 3 or 5-3)")
    assert enumeration.alternative_total(m) == 8
    m = enumeration.ALTERNATIVE_COUNT.search("Hold over (5, 3 or 5, 3)")
    assert enumeration.alternative_total(m) is None


def total_of(clue):
    m = enumeration.ALTERNATIVE_COUNT.search(clue)
    return m and enumeration.alternative_total(m)


def test_a_comma_or_a_note_on_the_words_may_stand_in_a_choice_of_counts():
    assert total_of("Row about nothing (2, 3, or 3, 2)") == 5
    assert total_of("Essential to breeders (two words\u20145, 5 or 4, 6)") == 10
    assert total_of("Essential to breeders (two words\u20145, 5 or 4, 7)") is None
    assert total_of("Essential to breeders (two words\u20145, 5)") is None


if __name__ == "__main__":
    _calls.run(globals())
