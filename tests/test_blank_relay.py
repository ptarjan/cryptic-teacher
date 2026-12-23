"""BLANK_RELAY: a light left with no clue is laid from both readers' cached lines where its place among its neighbours, its count and its
rows' words all agree. A pure test on built lines (no OCR, no page); the column of filler clues sets the page's pitch and indent."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

CLUES = [(3, "Where the river meets the sea", "and turns to salt (5)"), (4, "Stay and look on but only", "for a limited time (6)"),
         (5, "Bird that is still one when", "it has lost its head (7)")]


def column(order=(3, 4, 5), extra=()):
    lines, y = [], 10
    text = {n: (a, b) for n, a, b in CLUES}
    for n in [*range(20, 28), *order]:
        first, last = text.get(n, ("Some filler words in a row", "more filler words (5)"))
        lines += [(100, y, 440, y + 20, f"{n} {first}"), (130, y + 21, 330, y + 41, last)]
        if n == 4:
            lines += [(340, y + 21, 430, y + 41, w) for w in extra]
        y += 84
    return [(1000, lines)]


def entries():
    lengths = {3: 5, 4: 6, 5: 7}
    held = {3: "Where the river meets the sea and turns to salt", 4: "", 5: "Bird that is still one when it has lost its head"}
    return {f"{n}-across": {"number": n, "direction": "across", "length": lengths[n], "clue": {"text": held[n]}} for n in lengths}


def lay(readers):
    return fa.blank_relaid_text(readers, fa._cut_lines(readers), entries(), "4-across")


def test_laid_between_its_neighbours():
    readers = [column(), column()]
    assert lay(readers) == ("Stay and look on but only for a limited time", "6")


def test_out_of_place():
    order = (4, 3, 5)  # the line stands before the clue ahead of it: another list's
    assert lay([column(order), column(order)]) is None


def test_a_word_boxed_on_its_rows_and_left_out():
    assert lay([column(), column(extra=["evening"])]) is None


def test_one_reader_alone():
    assert lay([column(), column(order=(3, 5))]) is None


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
