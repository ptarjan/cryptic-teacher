"""Rules of a Listener page told by where a line stands or by what the page was seen to print: another puzzle's footnote, a double
issue on two pages, a number the diagram leaves out, a line quoted whole, and clues in another language."""
import datetime
import unittest

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed
import integrity_dates
import reconstruct_grid
import shared_pages
import source_rows

ABOVE, NOTE, OWN = [340, 724, 785, 784, "No. 46-Dickens"], [449, 2061, 668, 2091, "*One letter missing"], [213, 2127, 902, 2192, "No. 47-(0verseas) Canada"]


def held(lines, number=47):
    return typed.signs_untyped([lines] * 2, {"opus": {"1-across": ("Boys advised", None)}}, "", None, number)


def test_a_footnote_over_the_puzzles_own_heading_is_the_other_puzzles():
    assert held([ABOVE, NOTE, OWN]) is None
    for lines, number in (([ABOVE, NOTE, OWN], None), ([ABOVE, NOTE, OWN], 46), ([ABOVE, NOTE], 47), ([NOTE, OWN], 47),
                          ([ABOVE, NOTE, [1000, 2127, 1500, 2192, "No. 47-Canada"]], 47),   # another column
                          ([[1000, 724, 1500, 784, "No. 46-Dickens"], NOTE, OWN], 47),
                          ([ABOVE, OWN, [449, 3000, 668, 3030, NOTE[4]]], 47)):
        assert "One letter missing" in held(lines, number), (lines, number)


def test_a_double_issue_on_two_pages_is_one_date(tmp_path):
    day = datetime.date(1989, 12, 21)
    assert shared_pages.together("listener-3036", "listener-3035", day)
    assert not shared_pages.together("listener-3036", "listener-3035")
    assert not shared_pages.together("listener-3036", "listener-3035", datetime.date(1989, 12, 28))
    assert not shared_pages.together("listener-3036", "listener-3037", day)
    good = ["1989-12-21", "1", "a", "No. 1", "21/28 DECEMBER 1989", "2", "b", "No. 2", "21/28 DECEMBER 1989", "seen"]
    for at, bad in ((None, None), (3, "No. 3"), (4, "21 DECEMBER 1989"), (8, "28 DECEMBER 1989"), (6, "a"), (0, "1989-12-28"), (9, "")):
        row = [bad if i == at else v for i, v in enumerate(good)]
        table = tmp_path / f"{at}.tsv"
        table.write_text("head\n" + "\t".join(row) + "\n")
        if at is None:
            assert shared_pages.issues(table) == {(1, 2): day}
        else:
            with unittest.TestCase().assertRaises(ValueError):
                shared_pages.issues(table)


def test_a_number_the_diagram_leaves_out_needs_its_row_and_every_start_numbered(tmp_path):
    table = tmp_path / "skips.tsv"
    table.write_text("head\nlistener-0\t2\t1\t3\tseen\n")
    at = {(0, 0): 1, (0, 2): 3, (1, 0): 4}
    assert source_rows.skipped_numbers("listener-0", at, set(at), table) == {2}
    assert not source_rows.skipped_numbers("listener-1", at, set(at), table)
    assert not source_rows.skipped_numbers("listener-0", at, {*at, (2, 2)}, table)
    assert not source_rows.skipped_numbers("listener-0", {**at, (1, 1): 2}, {*at, (1, 1)}, table)
    assert reconstruct_grid.in_order(at, (), {2}) and not reconstruct_grid.in_order(at)
    assert not reconstruct_grid.in_order({(0, 0): 1, (0, 2): 4}, (), {2})


def test_a_line_quoted_whole_keeps_its_last_variations_count():
    line = "Theme-word A (8). Variations: 29 (8) and 2D (7)"
    table = {"listener-0": {"1-across": f'page seen: the line reads "{line}", and its last count is the last variation\'s'}}
    assert typed.quoted_lines("listener-0", {"1-across": (line, None)}, {"1-across"}, table) == ["1-across"]
    assert not typed.quoted_lines("listener-0", {"1-across": (line, None)}, set(), table)
    assert not typed.quoted_lines("listener-0", {"1-across": (line.replace("29", "28"), None)}, {"1-across"}, table)


def test_only_the_named_languages_own_lone_words_pass(tmp_path):
    table = tmp_path / "language.tsv"
    table.write_text("head\nlistener-0\tItalian\tAn Italian crossword\tseen\n")
    clues = {"1-across": ("Idea e opera", None), "2-down": ("Idea b opera", None)}
    said = ["_An Italian crossword_ in verse"] * 2
    assert typed.foreign_lines("listener-0", clues, said, table) == ["1-across"]
    assert typed.foreign_lines("listener-1", clues, said, table) == []
    assert typed.foreign_lines("listener-0", clues, [said[0], "A crossword"], table) == []
    table.write_text("head\nlistener-0\tItalian\tA crossword\tseen\n")
    with unittest.TestCase().assertRaises(ValueError):
        typed.foreign_lines("listener-0", clues, said, table)


def test_a_heading_lists_a_misprinted_number_as_the_light_its_clue_is_of():
    lights, moved = {"7-down", "22-down", "28-down"}, {"23-down": "28-down"}
    listed, why = typed.headed_groups("COCKTAILS DOWN: 7, 22, 23", lights, moved)
    assert why is None and listed[0]["lights"] == ["7-down", "22-down", "28-down"]
    assert "23, which is no light" in typed.headed_groups("COCKTAILS DOWN: 7, 22, 23", lights)[1]
    assert "24, which is no light" in typed.headed_groups("COCKTAILS DOWN: 7, 24", lights, moved)[1]
    assert typed.headed_groups("DOWN: 23", lights | {"23-down"}, moved)[0][0]["lights"] == ["23-down"]


def test_the_write_gate_lets_only_the_two_listeners_of_one_page_or_issue_share_a_day():
    def flags(number, day, other, its_day):
        day, its_day = datetime.date.fromisoformat(day), datetime.date.fromisoformat(its_day)
        below = (other, its_day, f"listener-{other}")
        return integrity_dates.order_flags(day, f"listener-{number}", below, None, jumbo=lambda *_: False)
    assert flags(2724, "1983-12-22", 2723, "1983-12-22") == []
    assert flags(3036, "1989-12-21", 3035, "1989-12-21") == []
    assert flags(2725, "1983-12-22", 2724, "1983-12-22")
    assert flags(2724, "1983-12-15", 2723, "1983-12-22")
    assert flags(3036, "1989-12-28", 3035, "1989-12-28")
    first = (2724, datetime.date(1983, 12, 22), "listener-2724")
    assert integrity_dates.order_flags(first[1], "listener-2723", None, first, jumbo=lambda *_: False) == []


if __name__ == "__main__":
    _calls.run(globals())
