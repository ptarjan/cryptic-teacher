"""A loose clue whose count the paper printed wrong is held to its light by the count meant (source_rows.meant_lines), and
keeps the count as printed."""
import _calls
import _path  # puts tools/ on sys.path
import groups
import puzzle_integrity
import source_rows
import unclued_counts


LINES = [*({"clue": {"text": f"Bird {n}", "enumeration": "4"}} for n in range(35)),
         {"clue": {"text": "Legislature seat o' chair broken", "enumeration": "9"}}]
SIZES = [*[4] * 35, 10]


def test_the_row_mends_the_one_count():
    assert unclued_counts.loose_misfit("", LINES, SIZES)
    assert unclued_counts.loose_misfit("", source_rows.meant_lines({"id": "listener-729"}, LINES), SIZES) is None
    assert LINES[35]["clue"]["enumeration"] == "9"


def test_another_puzzle_or_count_is_left():
    assert source_rows.meant_lines({"id": "listener-730"}, LINES) == LINES
    other = [*LINES[:35], {"clue": {"text": "Legislature", "enumeration": "8"}}]
    assert source_rows.meant_lines({"id": "listener-729"}, other) == other


def test_a_second_number_that_names_a_letter_counts_nothing():
    page = {"id": "listener-1", "preamble": "In down clues, a number after the length in brackets indicates one letter of the answer."}
    lines = [{"clue": {"text": "Bunglers", "enumeration": said}} for said in ("8;5", "3,4;7", "4;5", "8")]
    assert [m["clue"]["enumeration"] for m in source_rows.meant_lines(page, lines)] == ["8", "3,4", "4;5", "8"]
    assert groups.off_grid_count({**page, "offGrid": lines, "entries": []}, "1-offgrid") == 8
    assert source_rows.meant_lines({**page, "preamble": "Numbers in brackets are lengths."}, lines) == lines


def test_a_heading_gives_the_length_of_the_lines_under_it():
    lines = [{"heading": "5-LETTER WORDS", "clue": {"text": "Bird"}}, {"clue": {"text": "Fish"}}, {"heading": "Four-letter words.", "clue": {"text": "Beast"}}]
    assert unclued_counts.headed_sizes(lines) == [5, 5, 4]
    assert unclued_counts.spare_twos("", lines)     # no word of two letters is clued, so such a light may have none
    assert unclued_counts.loose_misfit("", lines, [4, 5, 5]) is None
    assert unclued_counts.loose_misfit("", lines, [4, 4, 5])
    assert unclued_counts.headed_sizes([*lines, {"heading": "DOWN", "clue": {"text": "Insect"}}]) == []
    assert unclued_counts.headed_sizes([*lines, {"clue": {"text": "Insect", "enumeration": "4"}}]) == []
    assert unclued_counts.loose_misfit("", [*lines, {"heading": "DOWN", "clue": {"text": "Insect"}}], [4, 4, 5, 9]) is None


def test_one_change_to_every_count_is_held_to_each():
    lines = [{"clue": {"text": "Bird", "enumeration": n}} for n in ("7", "6", "4,2")]
    two = {"across": {-2}, "down": {-2}, "changed": None, "most": None}
    assert unclued_counts.loose_misfit("", lines, [5, 4, 4], two) is None
    assert unclued_counts.loose_misfit("", lines, [5, 4, 5], two)
    assert unclued_counts.loose_misfit("", lines, [5, 4, 5], {**two, "most": 3}) is None


def test_unclued_entries_round_the_edge_beside_numbered_ones():
    said = ("The younger is alluded to by six unclued entries in the clockwise perimeter, together with the three other unclued entries.")
    assert unclued_counts.unclued_said(said) == (3, None)
    side = {"position": {"x": 0, "y": 0}, "clue": {"lines": []}, "unnumbered": True, "length": 3}
    page = {"id": "listener-1", "preamble": said.replace("three", "one"), "looseClues": True, "offGrid": [{"clue": {"text": "Bird"}}],
            "squareLabels": [[".", ".", "."], ["1", ".", "."], ["2", ".", "."], [".", ".", "."]], "entries": [
        {**side, "number": 3, "direction": "across"}, {**side, "number": 4, "direction": "across", "position": {"x": 0, "y": 3}},
        {"number": 1, "direction": "across", "position": {"x": 0, "y": 1}, "length": 3, "clue": {"lines": []}},
        {"number": 2, "direction": "across", "position": {"x": 0, "y": 2}, "length": 3, "clue": {"lines": []}},
        {**side, "number": 5, "direction": "down", "length": 4}, {**side, "number": 6, "direction": "down", "length": 4, "position": {"x": 2, "y": 0}}]}
    assert unclued_counts.unclaimed_sizes(page) == [3, 3]
    assert puzzle_integrity.no_number_faults(page) == []
    page["entries"][0].pop("unnumbered")
    assert puzzle_integrity.no_number_faults(page)


if __name__ == "__main__":
    _calls.run(globals())
