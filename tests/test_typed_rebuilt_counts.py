"""Counts, lost digits and clue numbers of typed pages, settled by the lights of the grid (file_typed_pages)."""
from unittest import mock

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ftp


def test_one_unread_part_is_rebuilt_from_the_light():
    said = {"13-across": ("Query method (3, 2, {?}, 2)", None), "6-down": ("Stanza (7,{?},5)", None),
            "1-down": ("Two lost ({?}, 2, {?})", None), "2-down": ("All lost ({?})", None),
            "3-down": ("Too short ({?}, 6)", None), "4-down": ("(4, 6) Linked ({?}, 6)", None),
            "5-down": ("(5, 7) Master (4, 2) of none ({?}, 6)", None)}
    lengths = {"13-across": 10, "6-down": 15, "1-down": 9, "2-down": 9, "3-down": 6, "4-down": 15, "5-down": 15, "7-down": 15}
    kept = dict(said)
    lost = {}
    assert ftp.rebuilt_counts({"sonnet": said}, lengths, lost) \
        == {"13-across": "3,2,3,2", "6-down": "7,3,5", "2-down": "9", "4-down": "24,6"}
    assert lost == {"13-across": "3,2,\u25af,2", "6-down": "7,\u25af,5", "2-down": "\u25af", "4-down": "\u25af,6"}
    assert said["13-across"] == ("Query method", "3,2,3,2")
    assert {k: v for k, v in said.items() if k not in ("13-across", "2-down", "4-down", "6-down")} \
        == {k: v for k, v in kept.items() if k not in ("13-across", "2-down", "4-down", "6-down")}


def test_a_blotted_digit_must_fit_the_light():
    said = {"1-across": ("Blot", "#2"), "2-across": ("Blot (1#)", None), "3-across": ("Two (5, #)", None)}
    lost = {}
    assert ftp.rebuilt_counts({"sonnet": said}, {"1-across": 12, "2-across": 7, "3-across": 9}, lost) \
        == {"1-across": "12", "3-across": "5,4"}
    assert lost == {"1-across": "\u25af2", "3-across": "5,\u25af"}
    assert said["2-across"] == ("Blot", "1{?}")


def test_a_count_one_reader_read_whole_is_not_damaged():
    lost = {}
    ftp.rebuilt_counts({"a": {"1-across": ("Blot", "#2")}, "b": {"1-across": ("Blot", "12")}}, {"1-across": 12}, lost)
    assert lost == {}


def test_a_down_clue_under_an_across_number():
    lengths = {"19-across": 6, "20-down": 7}
    clues = {"19-across": ("A", "6"), "19-down": ("B", "7")}
    assert ftp.misnumbered_across(lengths, clues) == ("19-down", "20-down")
    assert ftp.misnumbered_across(lengths, {**clues, "19-down": ("B", "6")}) is None
    assert ftp.misnumbered_across({"20-down": 7}, {"19-down": ("B", "7")}) is None


def test_a_misprinted_number_each_way():
    lengths = {"1-across": 8, "5-across": 6, "2-down": 6, "18-across": 5, "19-down": 7}
    clues = {"1-across": ("A", "8"), "2-across": ("B", "6"), "18-across": ("C", "5"), "2-down": ("D", "6"), "18-down": ("E", "7")}
    assert ftp.misnumbered_each_way(lengths, clues) == {"2-across": "5-across", "18-down": "19-down"}
    assert ftp.misnumbered_each_way(lengths, {**clues, "2-across": ("B", "5")}) == {}
    assert ftp.misnumbered_each_way(lengths, {**clues, "3-down": ("F", "4")}) == {}
    late = {k: clues[k] for k in ("1-across", "18-across", "2-across", "2-down", "18-down")}
    assert ftp.misnumbered_each_way(lengths, late) == {}  # its count fills 5 across, but it stands after 18


def test_a_misprint_a_wrong_typed_grid_calls_for_does_not_outvote_a_grid_the_print_fits():
    ours = ["..." + "#...", ".#.#.#.", ".......", "##.#.##", ".......", ".#.#.#.", "...#..."]
    numbers = ftp.lengths_of(ours)
    clues = {k: ("words", str(n)) for k, n in numbers.items()}
    assert ftp.outvoted(ours, {"a": ours, "b": ours}, clues) is None
    slip = next(k for k in numbers if k.endswith("down"))
    with mock.patch.object(ftp, "misnumbered_each_way", lambda lengths, _: {slip: "99-down"}):
        assert ftp.outvoted(ours, {"a": ours, "b": ours}, clues) is None


def test_the_row_of_a_misprinted_number_says_only_what_the_page_shows():
    assert "which its count fills" in ftp.slip_row("9-down", "19-down", ("B", "5"))[2]
    bare = ftp.slip_row("9-down", "19-down", ("B", None))[2]
    assert "count" not in bare and "in whose place in the list it stands" in bare


def test_a_misprinted_number_where_no_count_is_printed():
    lengths = {"17-down": 7, "19-down": 5, "21-down": 6}
    clues = {"17-down": ("A", None), "9-down": ("B", None), "21-down": ("C", None)}
    assert ftp.misnumbered_each_way(lengths, clues) == {"9-down": "19-down"}
    late = {"17-down": ("A", None), "21-down": ("C", None), "9-down": ("B", None)}
    assert ftp.misnumbered_each_way(lengths, late) == {}
    assert ftp.misnumbered_each_way(lengths, {**clues, "21-down": ("C", "6")}) == {}


if __name__ == "__main__":
    _calls.run(globals())
