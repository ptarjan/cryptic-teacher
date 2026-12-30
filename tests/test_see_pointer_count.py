import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import enumeration
import fa_clues
import file_typed_pages
import ocr_clues
import source_rows


def test_bracketed_number_after_see_is_a_pointer():
    assert enumeration.disagrees({"text": "See (41)."}, {2}) is None
    assert enumeration.disagrees({"text": "A long walk (41)."}, {2}) == "41"


def test_the_pointers_number_stays_on_its_words():
    clue = {"text": "See (41)."}
    assert enumeration.left_count(clue["text"], {2}) is None
    assert not enumeration.unsplit(clue, {2})
    assert enumeration.left_count("See (2).", {2}) == "See"
    assert enumeration.unsplit({"text": "See (2)."}, {2})


#: No filed clue's words: one filed is seen printed already (Listener 296's "Describes practiser of (38).").
CITES = "Describes a made-up maker of (38)."


def test_a_light_cited_after_the_last_word_is_the_clues_own_where_it_was_seen_printed():
    assert file_typed_pages.needs_look(CITES), "a closer look is asked for"
    assert "(38)" in ocr_clues.fault(CITES, None, 5), "a count misread looks the same until then"
    source_rows.see_print("test-1", "28-down", CITES, "test")
    try:
        assert ocr_clues.fault(CITES, None, 5) is None
        assert enumeration.left_count(CITES, {5}) is None and not enumeration.unsplit({"text": CITES}, {5})
        assert enumeration.disagrees({"text": "Sort of (38)."}, {5}) == "38", "another clue is not vouched for"
    finally:
        del source_rows.PRINTED_LETTERS["test-1", "28-down"]
        source_rows._seen_texts.cache_clear()


def test_a_number_after_a_noun_is_a_count_until_it_is_seen_printed():
    said, two = "A long made-up walk (41).", "A long made-up walk (7.8)."
    assert enumeration.citing_end(said) is None and enumeration.citing_end("What we long for (4)") == 4
    assert enumeration.disagrees({"text": said}, {5}) == "41"
    for text in (said, two):
        source_rows.see_print("test-1", text, text, "test")
    try:
        assert enumeration.disagrees({"text": said}, {5}) is None, "the print's own brackets: \"=(21).\", Listener 274"
        assert not enumeration.bracketed_pointer(said, {41}), "one that fills the light is its count"
        assert not enumeration.bracketed_pointer(two, {5}), "nor is a count of two words a light"
    finally:
        for text in (said, two):
            del source_rows.PRINTED_LETTERS["test-1", text]
        source_rows._seen_texts.cache_clear()


def test_two_words_each_is_the_prints_own_note():
    assert not fa_clues.count_spliced("Two of a kind (two words each*)") and not fa_clues.count_spliced("A pair (two words each)")
    assert fa_clues.count_spliced("A blooming fire-iron (two words hood)")
    assert fa_clues.count_spliced("A blooming fire-iron (two words each hood)")


if __name__ == "__main__":
    _calls.run(globals())
