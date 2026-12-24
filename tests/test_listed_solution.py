"""tools/listed_solution.py: the day before's answers printed as a word list under the day's grid."""
import _path  # first: puts tools/ on the path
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
