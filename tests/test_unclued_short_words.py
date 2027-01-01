#!/usr/bin/env python3
"""A count of unclued lights may give their length and quote the noun ("thirteen unclued two-letter 'words'", Listener
1193): it is read, so that many blank lights are accepted and any other number is still refused."""
import _calls
import _path  # puts tools/ on sys.path
import unclued_counts

SAID = "There are thirteen unclued two-letter 'words'."


def test_the_count_is_read_with_the_length_and_the_quotes():
    for noun in ("two-letter 'words'", "2-letter \u2018words\u2019", '"words"', "\u201clights\u201d", "two-letter words"):
        assert unclued_counts.unclued_said(f"There are thirteen unclued {noun}.")[0] == 13, noun


def test_that_many_are_accepted_and_another_number_refused():
    sizes = [2] * 13
    assert unclued_counts.loose_misfit(SAID, [], sizes) is None
    for wrong in (sizes[:12], sizes + [2]):
        assert unclued_counts.loose_misfit(SAID, [], wrong)


if __name__ == "__main__":
    _calls.run(globals())
