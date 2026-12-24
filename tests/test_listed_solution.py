"""tools/listed_solution.py: the day before's answers printed as a word list under the day's grid."""
import _path  # first: puts tools/ on the path
import _calls
import listed_solution

LINES = ["Y'DAY'SSOLUTION.-ACROSS: I, Fuchsia; 5. Bolster: 9, Re-", "mote; 34, Lowest.", "DowN: 1. Fervent: 2, Catspaw."]


def test_list_reads_from_its_caption():
    assert listed_solution.list_text(LINES).split() == (
        "ACROSS: 1 Fuchsia; 5 Bolster; 9 Remote; 34 Lowest. DowN; 1 Fervent; 2 Catspaw.".split())


def test_a_named_day_and_a_grid_heading_are_no_list():
    assert listed_solution.list_text(["SATURDAY'S SOLUTION.-ACROSS: 1, Fares."]) is None
    assert listed_solution.list_text(["YESTERDAY'S SOLUTION No. 8556", "ACROSS"]) is None


def test_a_word_two_readers_split_on_is_the_dictionary_one():
    readings = [{"1-across": "BRIDE", "5-across": "PHOXY"}, {"1-across": "BRLDE"}]
    assert listed_solution.agreed(readings, lambda light, word: word == "BRIDE") == {"1-across": "BRIDE"}


def test_a_worn_letter_no_crossing_checks_is_not_filed():
    entries = [{"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 6}]
    words = {"CEREAL"}
    assert listed_solution.checked({"1-down": "OEREAL"}, entries, lambda light, w: w in words) == {}
    assert listed_solution.checked({"1-down": "ROWTON"}, entries, lambda light, w: w in words) == {"1-down": "ROWTON"}


def test_a_torn_caption_is_evidence_and_a_grid_heading_is_not():
    row = [(0, 0, 9, 9, "Y'DAY'S"), (10, 0, 19, 9, "ACROSS:")]
    assert listed_solution.shows_list([row])
    assert not listed_solution.shows_list([[(0, 0, 9, 9, "YESTERDAY'S"), (10, 0, 19, 9, "SOLUTION No. 8556")]])


def test_an_askew_pages_lines_keep_their_order_and_reads_of_one_reader_add_up():
    askew = [(480, 727, 1572, 773, "9, Theirs; 10, Yu-"), (481, 708, 1568, 754, "Y'DAY'S SOLUTION.-ACROSS: 8, Vigo;")]
    assert [row[0][4][:4] for row in listed_solution.lines(askew)] == ["Y'DA", "9, T"]
    assert listed_solution.gathered([{"1-across": "FARES"}, {"5-across": "ASTI"}]) == {"1-across": "FARES", "5-across": "ASTI"}


def test_a_number_that_falls_is_another_list():
    assert listed_solution.rising({1: "FARES", 9: "SAGA", 2: "EXIT"}) == {1: "FARES", 9: "SAGA"}


if __name__ == "__main__":
    _calls.run(globals())
