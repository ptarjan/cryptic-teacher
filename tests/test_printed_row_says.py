"""A clue a crop was seen to print keeps a word twice running and "solution to puzzle"; a printed_letters row spelled
otherwise than the filer writes the clue says so."""
import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages
import ocr_clues
import source_rows

#: No filed clue's words: one filed may be seen printed already.
TWICE = "A made-up tramp got you going\u2014wubba wubba!"
OWN = "See the setter imagine solution to puzzle"


def test_a_word_twice_running_stands_only_where_seen_printed():
    assert file_typed_pages.needs_look(TWICE), "a closer look is asked for"
    assert any(why == "a word doubled" for _, why in ocr_clues.stray(TWICE))
    source_rows.see_print("listener-9999", "5-down", TWICE, "test")
    assert not any(why == "a word doubled" for _, why in ocr_clues.stray(TWICE))


def test_solution_to_puzzle_is_the_clues_own_only_where_seen_printed():
    assert "page's text" in ocr_clues.bled(OWN)
    source_rows.see_print("ftcryptic-99999", "21-down", OWN, "test")
    assert ocr_clues.bled(OWN) is None
    run_on = "A made-up clue solution to puzzle No 12"
    source_rows.see_print("ftcryptic-99999", "22-down", run_on, "test")
    assert "page's text" in ocr_clues.bled(run_on), "the page's own heading stays refused"


def test_a_row_spelled_otherwise_says_so():
    source_rows.see_print("listener-9999", "6-down", "Made-up words, one way", "test")
    said = source_rows.unmatched_row("listener-9999", "6-down", "Made-up words one way")
    assert "does not match" in said and "Made-up words, one way" in said
    assert source_rows.unmatched_row("listener-9999", "6-down", "Made-up words, one way") == ""
    assert source_rows.unmatched_row("listener-9999", "7-down", "Anything") == ""

def test_read_after_its_head_is_a_pointer():
    clues = {"33-down": ("Read after 51.", None)}
    assert file_typed_pages.points_at("33-down", "51-down", clues)
    assert not file_typed_pages.points_at("33-down", "4-down", clues)


if __name__ == "__main__":
    _calls.run(globals())
