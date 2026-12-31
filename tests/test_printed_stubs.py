#!/usr/bin/env python3
# Stub, notation and quote-before-'Tis clues pass the gates.
import _path  # puts tools/ on sys.path
import interleaved
import source_rows


def test_stub_and_notation_clues_lose_nothing():
    for text in ("Unclued (9)", "Thematic (5)", "_ 3 _ 8", "SNS", "A - S"):
        assert source_rows.no_clue_to_lose(text), text
    assert not source_rows.no_clue_to_lose("Thematic bird (5)")
    assert not source_rows.no_clue_to_lose("Variation of A (5)")


def test_leading_words_note_is_no_bleed():
    assert not interleaved.interleaved_clues({"15-down": "(two words) Listen to the music"})
    assert interleaved.interleaved_clues({"15-down": "Listen (two words) to the music"})


def test_quote_before_tis_is_print():
    import punctuation
    assert not punctuation.TWO_APOSTROPHES.search("''Tis here")
    assert not punctuation.TWO_APOSTROPHES.search("''Twixt cup and lip")
    assert punctuation.TWO_APOSTROPHES.search("''Twixter'' here")
    assert punctuation.TWO_APOSTROPHES.search("''Twin'' peaks")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
