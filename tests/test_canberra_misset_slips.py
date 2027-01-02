"""Slips the Canberra Times set in a clue's count, a pointer or a heading, and a count its preamble alters (made-up clues)."""
import _path  # puts tools/ on sys.path

import _calls
import file_trove_puzzles as ftp
import file_typed_pages as typed
import source_rows


def test_a_bracket_printed_as_another_mark_is_read_where_the_figures_fill_the_light():
    for printed, count, cells in (("worse )9)", "9", 9), ("worse )4, 5)", "4,5", 9), ("worse 98)", "8", 8), ("(at last) worse )7)", "7", 7)):
        words = printed[:printed.index("worse") + 5]
        assert typed.unopened_counts({"1-across": (printed, "")}, {"1-across": cells}) == ({"1-across": (words, count)}, None), printed


def test_figures_that_do_not_fill_the_light_are_not_read():
    for printed in ("worse )9)", "worse 98)"):
        assert typed.unopened_counts({"1-across": (printed, "")}, {"1-across": 5})[0] is None, printed
    for printed in ("worse (40.", "worse (40 winks", "worse 40"):
        said = {"1-across": (printed, "")}
        assert typed.unopened_counts(said, {"1-across": 5}) == (said, None), printed
    counted = {"1-across": ("worse (40.", "4")}
    assert typed.unopened_counts(counted, {"1-across": 4}) == (counted, None)


def test_a_closing_bracket_printed_as_a_nought_is_filed_as_printed_with_a_row():
    """"(40." and "(70" one way: the figures as printed, and the count they stand for in the row."""
    cells = {"1-across": 4, "2-down": 7, "3-down": 8, "4-down": 9, "5-down": 10}
    said = {"1-across": ("worse (40.", None), "2-down": ("aim", "70"), "3-down": ("fair", "3,50"), "4-down": ("old", "90"), "5-down": ("new", "10")}
    clues, why = typed.unopened_counts(said, cells)
    assert why is None and clues["1-across"] == ("worse", "40") and {k: v for k, v in clues.items() if k != "1-across"} == {
        k: v for k, v in said.items() if k != "1-across"}
    rows = typed.shut_as_nought("x-1", clues, cells)
    assert {k[1]: row[:2] for k, row in rows.items()} == {
        "1-across": ("40", "4"), "2-down": ("70", "7"), "3-down": ("3,50", "3,5"), "4-down": ("90", "9")}


def test_a_nought_that_could_be_the_counts_own_is_left():
    for count, cells in (("70", 8), ("10", 1), ("20", 2), ("100", 10), ("7", 7), (None, 7)):
        assert typed.shut_as_nought("x-1", {"1-down": ("aim", count)}, {"1-down": cells, "2-down": 21}) == {}, (count, cells)


def parsed(text, count):
    got, why = ftp.typed_lists({"1-down": (text, count), "1-across": ("Old bird", "4")})
    return got and got["down"][0], why


def test_a_pointer_that_trails_off_keeps_its_dots():
    for text in ("See 19 . . .", "See 19 \u2026", "See 19..."):
        clue, why = parsed(text, None)
        assert why is None and clue["text"] == text and clue["see"] == 19, (text, why)
    assert parsed("See 19 . . . and wait", None)[0] is None


def test_see_preamble_with_a_count_keeps_both():
    clue, why = parsed("See preamble", "5")
    assert why is None and clue["text"] == "See preamble" and clue["enums"] == {"5"} and clue["see"] is None


ACROSS = "1 Gave beer as a drink (8)\n5 Darwin gets into mind (6)\n9 A sailor at sea (5)\n"
DOWN = "1 Heathen in the dark (5)\n2 Related by the sea (7)\n3 A raid on the fort (4)\n"
OTHER = "1 Small brown bird (6)\n4 Large old house (3)\n8 Quiet sort of day (5)\n"


def stacked(heads="Australian cryptic 53\nEnglish cryptic 800\n", by="By CUSTOS\n"):
    return (f"Canberra Times (ACT : 1926 - 1995), Thursday 30 March 1989, page 12\n{heads}ACROSS\n{OTHER}DOWN\n{OTHER}Solution tomorrow\n"
            f"{by}ACROSS\n{ACROSS}DOWN\n{DOWN}Solution tomorrow\n")


def test_two_headings_together_go_each_to_its_own_lists():
    for heads in ("Australian cryptic 53\nEnglish cryptic 800\n", "English cryptic 800\nAustralian cryptic 53\n"):
        found = ftp.puzzles(stacked(heads))
        assert [what for what, _, _ in found] == ["australian", "cryptic"], found
        text = ftp.chosen(stacked(heads))
        assert "Gave beer" in text and "Small brown" not in text and ftp.label(text) == ("English cryptic 800", "Custos")


def test_headings_stay_where_they_stand_without_an_english_setter():
    for ocr in (stacked(by=""), stacked(by="By JOHN SMITH\n"), stacked(heads="English cryptic 800\n"),
                stacked(heads="Australian cryptic 53\nEnglish cryptic 800\nBy CUSTOS\n"), stacked(by="English cryptic 801\nBy CUSTOS\n")):
        lines = ocr.splitlines()
        opens = [i for i, x in enumerate(lines) if x == "ACROSS"]
        assert ftp.stacked_headings(lines, opens) == (lines, opens), ocr


#  1 across and 3 across are 3 squares, 1 down and 2 down 3: a grid of its edges
GRID = ["...", ".#.", "..."]
SAYS = "Every across answer must lose one letter before entry."


def test_counts_the_preamble_alters_are_read_by_its_row_alone():
    real = source_rows.counts_altered
    source_rows.counts_altered = lambda pid, note: {"across": {-1}, "down": {0}, "changed": None, "most": None} if note == SAYS else None
    try:
        ocr = f"Canberra Times (ACT : 1926 - 1995), Monday 9 July 1990, page 12\nEnglish cryptic 1256\nBy CUSTOS\n{SAYS}\nACROSS\n"
        clues = {"1-across": ("Bird", "4"), "3-across": ("Fish", None), "1-down": ("Cat", "3"), "2-down": ("Dog", "3")}
        assert ftp.altered_counts("x-1", ocr, clues, GRID) == {"1-across": 3}
        for light, count in (("1-across", "3"), ("1-across", "5"), ("1-down", "4"), ("7-across", "4")):
            assert ftp.altered_counts("x-1", ocr, {**clues, light: ("Bird", count)}, GRID) == {}, (light, count)
        assert ftp.altered_counts("x-1", ocr.replace(SAYS, ""), clues, GRID) == {}
    finally:
        source_rows.counts_altered = real


if __name__ == "__main__":
    _calls.run(globals())
