"""A loose clue whose count the paper printed wrong is held to its light by the count meant (source_rows.meant_lines), and
keeps the count as printed."""
import _calls
import _path  # puts tools/ on sys.path
import groups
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


if __name__ == "__main__":
    _calls.run(globals())
