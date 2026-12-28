"""REFERENCE_NUMBER: a number inside a clue that is the clue's own words (a reference to a light, a house number) is let through
unfit_blanked when two readers print it where the text has it, no count stands before it, and it is no neighbour's number run in;
a clue that wears another's number, a heading, the page's text or a neighbour's clue is still blank. Pure: no page, no model."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import ocr_clues

LENGTHS = {"1-across": 5, "7-down": 7, "8-down": 8, "9-across": 6, "17-down": 8, "22-down": 6, "24-across": 5, "25-across": 8, "26-down": 6}
OTHERS = {"24-across": ("Voyage East in junk", "5", None), "22-down": ("Affected by it", "6", None), "8-down": ("One way beak's writing in essay is novel", "8", None),
          "1-across": ("Square, like this crossword?", "5", None), "9-across": ("Derogatory observation about learner", "6", None)}


def run(lid, text, enum, readers):
    laid, blank = fa.unfit_blanked({**OTHERS, lid: (text, enum, None)}, {}, LENGTHS, {}, readers)
    return laid[lid][0], blank.get(lid)


def test_reference_opening_the_clue():
    both = "\n".join(["6 Illness that's commonly escaped (9)", "7 24 English trees (7)", "8 One way beak's writing in essay is novel (8,6)"])
    got = {}
    laid, blank = fa.unfit_blanked({**OTHERS, "7-down": ("24 English trees", "7", None)}, {}, LENGTHS, got, {"ch": both, "en5": both})
    assert laid["7-down"][0] == "24 English trees" and "7-down" not in blank and got["7-down"] == ["24"]


def test_number_inside_a_sentence_no_light_has():
    line = "17 Gilbert's employer of a resident Djinn at No 70 St Mary Axe (8)"
    text, why = run("17-down", "Gilbert's employer of a resident Djinn at No 70 St Mary Axe", "8", {"ch": line, "en5": line})
    assert text and why is None


def test_one_reader_is_not_enough():
    line = "7 24 English trees (7)"
    assert run("7-down", "24 English trees", "7", {"ch": line, "en5": "7 Something else"})[1]
    assert run("7-down", "24 English trees", "7", None)[1]


def test_run_ins_stay_blank():
    # the clue before ran into the next one: 22's own clue is laid, its words follow the number
    line = "Poles 22 Affected by it (6)"
    assert run("7-down", "Poles 22 Affected by it", "6", {"ch": line, "en5": line})[1]
    # the neighbour's number in the list (8 follows 7), whatever the readers print
    line = "7 8 One way beak's writing"
    assert run("7-down", "8 One way beak's writing", "7", {"ch": line, "en5": line})[1]
    # a clue of another list: no own number before it, so it is no reference of this light's
    line = "5 Blanket secured by new peg is flapping (8)"
    assert run("25-across", "5 Blanket secured by new peg is flapping", "8", {"ch": line, "en5": line})[1]
    # a count stands before the number: the next clue opens there
    line = "ACROSS 1 Dog (4-7) 9 Cheese (9)"
    assert run("26-down", "1 Dog (4-7) 9 Cheese", "6", {"ch": line, "en5": line})[1]
    # the page's text
    line = "2 Derry Street, London W8 5HF, by Friday 23 October."
    assert run("8-down", "2 Derry Street, London W8 5HF, by Friday 23 October.", "8", {"ch": line, "en5": line})[1]


def test_lookalike_digits_are_never_references():
    line = "27 1 Pagliacci has a famous one (8)"
    assert run("25-across", "1 Pagliacci has a famous one", "8", {"ch": line, "en5": line})[1]
    line = "28 0 Uno riots are well known (9)"
    assert run("25-across", "0 Uno riots are well known", "8", {"ch": line, "en5": line})[1]


def test_bled_takes_a_printed_number_only():
    assert ocr_clues.bled("24 English trees")
    assert ocr_clues.bled("24 English trees", ["24"]) is None
    assert ocr_clues.bled("Poles 22 Affected by it", ["24"])


def test_a_number_after_no_is_the_clues_own():
    assert not str(ocr_clues.bled("No. 1 Park Drive") or "").startswith("holds a clue number")
    assert ocr_clues.bled("Poles 22 Affected by it").startswith("holds a clue number")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("ok")
