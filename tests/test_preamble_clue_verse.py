"""A clue verse typed onto the end of a preamble is filed as the clues alone; any other ending stays."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft


LINES = ["Oh, vagrant man, when care appals;", "When glare on member falls", "In Delhi or in Rome;", "'Not so hot!' came the cry"]
CLUES = {f"{n}-across": t for n, t in zip((2, 9, 10, 11), LINES)}
HEAD = "Each line of doggerel holds a clue. (Punctuation should be ignored.)"


def test_the_verse_is_cut():
    assert ft.less_clue_verse(CLUES, HEAD + " " + " ".join(LINES)) == HEAD


def test_a_verse_that_is_not_every_clue_stays():
    for lines in (LINES[1:], LINES[:-1], [*LINES, "One more"]):
        said = HEAD + " " + " ".join(lines)
        assert ft.less_clue_verse(CLUES, said) == said


def test_a_plain_preamble_stays():
    assert ft.less_clue_verse(CLUES, HEAD) == HEAD


if __name__ == "__main__":
    _calls.run(globals())
