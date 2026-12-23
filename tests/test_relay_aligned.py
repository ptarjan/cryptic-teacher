"""RELAY's held-word check and line chain (fa._held_conflicts, fa._relay_chain), on lines built here after what RapidOCR printed on 1950s
Telegraphs: no OCR, no page. A word the laid clue adds is no misspelling of a later held word; a one-digit number's second line hangs
less than a two-digit one's; the column to the left takes no line of this one."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

RIGHT = 1000


def window(lines):
    """One window: eight filler clues (number at x 500, second line 30 px in: the page's pitch and hanging indent) over `lines`."""
    out, y = [], 10
    for n in range(20, 28):
        out += [(500, y, 840, y + 20, f"{n} Some filler words in a row"), (530, y + 21, 700, y + 41, "more filler words (5)")]
        y += 84
    return [(RIGHT, out + lines)]


def test_added_word_is_no_conflict():
    held = "They could help in the breaking, of 29 across"
    laid = "They could help in the making, or breaking, of 29 across"
    assert not fa._held_conflicts(laid, held)
    assert fa._held_conflicts("A song of the sea", "A sing of the sea")  # a known word a letter off still is one
    assert fa._held_conflicts("He is in margins, but the city is in Prance", "He is in margins, but the in France")


def test_one_digit_indent_and_left_column():
    two = window([(500, 700, 850, 720, "2 The actor who is old in the mak-"),
                  (100, 721, 420, 741, "amusements in another column (9)"),
                  (517, 721, 840, 741, "ings of what has so often trans-"),
                  (519, 742, 700, 762, "ported him (9)")])
    chain = fa._relay_chain(two, 2, "theactor")
    assert [max(line, key=lambda w: w[2])[4] for line in chain] == [
        "2 The actor who is old in the mak-", "ings of what has so often trans-", "ported him (9)"]


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
