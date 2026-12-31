#!/usr/bin/env python3
# A linked head's label that misprints a further number, "18, 6" for "18, 8" (Canberra, 1987-09-18).
#
#     python3 tests/test_linked_label_misprint.py
"""A clue_number_wrong row may open with a linked label: number_slips mends it and own_left reads its number."""
import _calls
import _path  # puts tools/ on sys.path
import file_held_copies as held_copies
import file_typed_pages as ft
import source_rows

ROW = ("18, 6 Some words (7, 7)", "18, 8 Some words (7, 7)", "a made-up row")


def test_number_slips_mends_the_label():
    table = {("canberra-1", "18-down"): ROW}
    assert ft.number_slips("canberra-1", {"18-down": ("(18, 6) Some words", "7,7")}, table) == {
        "18-down": ("(18, 8) Some words", "7,7")}


def test_number_slips_reads_a_label_with_its_comma_out_of_place():
    table = {("canberra-1", "12-across"): ("12 9, 22 that is so (4, 4)", "12, 9 22 that is so (4, 4)", "a made-up row")}
    assert ft.number_slips("canberra-1", {"12-across": ("9, 22 that is so", "4,4")}, table) == {
        "12-across": ("(12, 9) 22 that is so", "4,4")}


def test_number_slips_reads_a_label_that_names_its_direction():
    table = {("canberra-1", "27-across"): ("27 1 down. Some words (8, 6)", "27, 1 down. Some words (8, 6)", "a made-up row")}
    assert ft.number_slips("canberra-1", {"27-across": ("1 down. Some words", "8,6")}, table) == {
        "27-across": ("(27, 1D) Some words", "8,6")}


def test_number_slips_keeps_the_readers_own_stops():
    table = {("canberra-1", "12-across"): ("12 9, 22 that is; so (4, 4)", "12, 9 22 that is; so (4, 4)", "a made-up row")}
    assert ft.number_slips("canberra-1", {"12-across": ("9, 22 that is: so", "4,4")}, table) == {
        "12-across": ("(12, 9) 22 that is: so", "4,4")}


def test_number_slips_drops_a_label_the_light_does_not_have():
    table = {("canberra-1", "16-across"): ("16, 11 Some words (7)", "16 Some words (7)", "a made-up row")}
    assert ft.number_slips("canberra-1", {"16-across": ("(16, 11) Some words", "7")}, table) == {"16-across": ("Some words", "7")}


def test_own_left_reads_the_number_before_the_comma(monkeypatch):
    monkeypatch.setattr(source_rows, "CLUE_NUMBER_WRONG", {("canberra-1", "18-down"): ROW})
    own = {"6-down": ("Other words", 7)}
    assert ft.own_left("canberra-1", {"18-down": (", 8 Some words", "7, 7")}, own) == own


def test_a_comma_typed_as_a_stop():
    assert held_copies.apart("D 18.6 Some words (7, 7)") == "D 18, 6 Some words (7, 7)"
    assert held_copies.apart("D 18. Some words (7)") == "D 18. Some words (7)"


if __name__ == "__main__":
    _calls.run(globals())
