#!/usr/bin/env python3
import _calls
import _path  # puts tools/ on sys.path


"""A light the preamble names by its place after the clue lines ("a 12th unnumbered entry") is one more with no clue."""
import unclued_counts

SAID = "Eleven unnumbered entries reveal a phrase of two words (one of which also appears as a 12th unnumbered entry)."
LINES = [{"clue": {"text": "A definition"}} for _ in range(11)]


def test_eleven_lines_and_the_twelfth_entry_make_twelve_lights():
    assert unclued_counts.loose_misfit(SAID, LINES, [5] * 12) is None


def test_any_other_number_is_refused():
    assert unclued_counts.loose_misfit(SAID, LINES, [5] * 11)
    assert unclued_counts.loose_misfit(SAID, LINES[:10], [5] * 11)
    assert unclued_counts.loose_misfit("Eleven entries.", LINES, [5] * 12)


if __name__ == "__main__":
    _calls.run(globals())
