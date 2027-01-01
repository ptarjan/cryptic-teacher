#!/usr/bin/env python3
"""Forms the Mephisto prints that the filer once refused: a lopsided diagram, the prize address, a dash before "two words", a
space before a comma, "see above" with no preamble on the page, a figure the clue asks about, one list with no Down heading."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import _calls
import enumeration
import file_held_copies as held
import file_typed_pages as ft
import interleaved

LOPSIDED = ["r.....", "......", "......", "......", "......", "......"]


def test_a_lopsided_grid_stands_where_every_light_is_counted():
    clues = {k: ("x", str(n)) for k, n in ft.lengths_of(LOPSIDED).items()}
    two, light = {"a": LOPSIDED, "b": LOPSIDED}, next(iter(clues))
    assert not ft.half_turn_printed("mephisto-1", LOPSIDED, {})
    assert ft.typed_bars(two, clues) == (LOPSIDED, None)
    assert ft.typed_bars(two, {**clues, light: (f"x ({clues[light][1]}, two words)", None)}) == (LOPSIDED, None)
    # one uncounted light, one with no clue, or a single typing, and a bar may be missing
    assert "half-turn" in ft.typed_bars(two, {**clues, light: ("x", None)}, {light})[1]
    assert "half-turn" in ft.typed_bars(two, {k: v for k, v in clues.items() if k != light}, silent={light})[1]
    assert "half-turn" in ft.typed_bars({"sourced": LOPSIDED}, clues, sourced=True)[1]


def test_the_prize_address_and_closing_date_are_no_preamble():
    for text in ("to the first five correct solutions opened.",
                 "12 Coley Street, London W.C.99, not later than April 9. \u00a32 book tokens to the first five correct solutions opened.",
                 "Book tokens for the first three correct solutions opened"):
        assert ft.PRIZE_LINE.fullmatch(text), text
    for text in ("{?} later than April 9. \u00a32 book tokens to the first five correct solutions opened.",
                 "Across clues are normal. \u00a32 book tokens to the first five correct solutions opened.",
                 "12 Coley Street, London W.C.99"):
        assert not ft.PRIZE_LINE.fullmatch(text), text


def test_a_dash_may_stand_before_the_word_count():
    assert enumeration.worded("In their production. (10 \u2014 two words)") == (10, 2)
    assert enumeration.worded("In their production (10-two words)") == (10, 2)
    assert held.worded_total("In their production (4-6)") is None
    assert not interleaved.interleaved_clues({"8-across": "In their production. (10 \u2014 two words)"})
    assert interleaved.interleaved_clues({"8-across": "In their (production notice a food short words)"})


def test_a_space_before_a_comma_is_closed():
    assert ft.closed_commas({"15-across": ("Of little importance , so it's said", "5")}) == {
        "15-across": ("Of little importance, so it's said", "5")}


def test_see_above_is_the_clues_own_where_two_looks_see_no_preamble():
    def puzzle(text):
        return {"id": "p", "entries": [{"number": 31, "direction": "down", "length": 4, "clue": {"text": text}}]}
    poet = puzzle("Cancelled edition of Latin poet \u2014 see above")
    assert "31-down" in ft.unintroduced(poet) and ft.unintroduced(poet, bare=True) is None
    assert "31-down" in ft.unintroduced(puzzle("See preamble"), bare=True)
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {n: Path(tmp) / n for n in ("reader", "l1", "l2")}
        for folder in dirs.values():
            folder.mkdir()
        looks = {n: dirs[n] for n in ("l1", "l2")}
        (dirs["l1"] / "x.note.txt").write_text("preamble: none\n", encoding="utf-8")
        assert not ft.seen_bare({"r": dirs["reader"]}, looks, "x")
        (dirs["l2"] / "x.note.txt").write_text("preamble: none\n", encoding="utf-8")
        assert ft.seen_bare({"r": dirs["reader"]}, looks, "x")
        (dirs["reader"] / "x.note.txt").write_text("preamble: Clues are jumbled.\n", encoding="utf-8")
        assert not ft.seen_bare({"r": dirs["reader"]}, looks, "x")


def test_a_figure_the_clue_asks_about_stays_in_its_words():
    text = "Illiterate (10) \u2013 or should it be (9)?"
    puzzle = {"entries": [{"number": 34, "direction": "across", "clue": {"text": "Illiterate (10) \u2013 or should it be", "enumeration": "9"}},
                          {"number": 35, "direction": "across", "clue": {"text": "Plain", "enumeration": "4"}}]}
    ft.asked_back(puzzle, {"34-across": (text, None), "35-across": ("Plain", "4")})
    assert [e["clue"] for e in puzzle["entries"]] == [{"text": text}, {"text": "Plain", "enumeration": "4"}]


def test_one_list_with_no_down_heading_goes_to_the_lights_of_its_numbers():
    lengths = {"1-across": 5, "2-down": 4, "3-down": 6}
    with tempfile.TemporaryDirectory() as tmp:
        whole, apart = Path(tmp) / "a.txt", Path(tmp) / "b.txt"
        whole.write_text("A 1 One clue (5)\nA 2 Two clue (4)\nA 3 Three clue (6)\n", encoding="utf-8")
        apart.write_text("A 1 One clue (5)\nD 2 Two clue (4)\nD 3 Three clue (6)\n", encoding="utf-8")
        moved = ft.undivided_list([whole, apart], lengths)
        assert held.typed_clues([whole], moved) == held.typed_clues([apart], moved)
        assert ft.undivided_list([apart], lengths) == {}  # no file gives the list one direction
        assert ft.undivided_list([whole], {**lengths, "3-across": 4}) == {}  # a number with lights both ways
        assert ft.undivided_list([whole], {**lengths, "4-down": 4}) == {}  # a light with no clue
        assert ft.undivided_list([whole], None) == {}


def test_the_looks_preamble_is_filed_where_the_readers_typed_the_prize_notice():
    notice = "{?} later than April 9. \u00a32 book tokens to the first five correct solutions opened."
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {n: Path(tmp) / n for n in ("a", "b", "l1", "l2")}
        for name, folder in dirs.items():
            folder.mkdir()
            said = notice if name in "ab" else "Across clues lack a hidden word."
            (folder / "p.note.txt").write_text(f"title: none\nsetter: none\npreamble: {said}\n")
        readers, looks = ({n: dirs[n] for n in names} for names in (("a", "b"), ("l1", "l2")))
        puzzle = {"id": "p"}
        assert ft.typed_preamble(puzzle, readers, looks, "p") is None
        assert puzzle["preamble"] == "Across clues lack a hidden word."
        one = {"id": "p"}
        ft.typed_preamble(one, readers, {"l1": dirs["l1"]}, "p")
        assert not one.get("preamble")


def test_a_page_held_as_an_edition_picture_is_found():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "Item" / "1981-02-01"
        folder.mkdir(parents=True)
        pages = [{"leaf": 0, "file": "GALE_FP1.pdf"}, {"leaf": 1, "file": "GALE_FP2.pdf"}]
        for p in pages:
            (folder / f"leaf_{p['leaf']:04d}.jpg").write_bytes(b"x")
        (folder / "pages.json").write_text(json.dumps({"crossword_pages": pages[:1]}))
        assert ft.edition_picture(tmp, "Item/1981-02-01") == ("GALE_FP1.pdf", folder / "leaf_0000.jpg")
        (folder / "pages.json").write_text(json.dumps({"crossword_pages": pages}))
        assert ft.edition_picture(tmp, "Item/1981-02-01") is None  # two pages, and no leaf told
        assert ft.edition_picture(tmp, "Item/1981-02-01", 1) == ("GALE_FP2.pdf", folder / "leaf_0001.jpg")
        assert ft.edition_picture(tmp, "GALE_FP1.pdf") is None and ft.edition_picture(tmp, None) is None


if __name__ == "__main__":
    _calls.run(globals())
