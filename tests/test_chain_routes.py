#!/usr/bin/env python3
import _calls
import _path  # puts tools/ on sys.path


"""Chains clued by their routes through lettered squares, and way letters only a closer look saw (Listeners 2349, 1606)."""
import file_typed_pages
import unclued_counts

SAID = ("Six ‘chains’ join the top left corner of the diagram to the bottom right corner; the six routes are via the "
        "squares ADM, ACLM, ABEFLM, ABGHLM, ABKM, and AJM, though this is not the order in which the chains are clued.")
LINES = [{"clue": {"text": "Gape, Doric, weight."}}] * 6


def test_a_line_for_each_route_is_no_missing_light():
    assert unclued_counts.loose_misfit(SAID, LINES, [14] * 8) is None


def test_a_line_short_of_the_routes_is_not_let_through():
    assert not unclued_counts.by_routes(SAID, LINES[:5], [14] * 8)
    assert not unclued_counts.by_routes("Six chains join the corners.", LINES, [14] * 8)


def test_a_way_letter_seen_by_a_closer_look_is_typed():
    typings = {"a": {"12-across": ("The law of the cloister", "3")}}
    assert file_typed_pages.ways_untyped(typings, "R = reversed")
    assert file_typed_pages.ways_untyped(typings, "R = reversed", {"12-across": "12R"}) is None
    assert file_typed_pages.ways_untyped(typings, "R = reversed", {"12-across": "12.R"}) is None
    assert file_typed_pages.turned_lights({"12-across": "12.R"}, ["12-across"], "R=reversed.") == ({"12-across"}, None)
    assert file_typed_pages.turned_lights({"12-across": "12. Run"}, ["12-across"], "R=reversed.") == (set(), None)


if __name__ == "__main__":
    _calls.run(globals())
