#!/usr/bin/env python3
# Does tools/gale_preamble.py find the setter's preamble on a Listener page's words
# (the rows over the ACROSS heading in its column, after the competition's notice), file it only
# where two OCR engines print the same words (not two RapidOCR models), leave it unset where
# the engines differ, no notice ends above it, or its text opens on a lower-case word, and
# set the print's curly quotes?
#
#     python3 tests/test_gale_preamble.py
#
# Synthetic words only: no OCR, nothing read from disk.
import _path  # puts tools/ on sys.path
import gale_preamble as gp
import quotes

ACROSS = (100, 500, 200, 530, "ACROSS")
DOWN = (700, 900, 800, 930, "DOWN")
LINES = ([(540 + 30 * i, 565 + 30 * i, 100, 600, f"{i + 1}. A clue (5)") for i in range(8)], [])
LISTS = ((ACROSS, DOWN), LINES)


def page(rows, y0=100):
    """Words (x0, y0, x1, y1, text) of rows of text, one box a word, 30 px a row."""
    out = []
    for r, text in enumerate(rows):
        x = 100
        for w in text.split():
            out.append((x, y0 + 30 * r, x + 12 * len(w), y0 + 30 * r + 24, w))
            x += 12 * len(w) + 12
    return out


NOTICE = ["Prizes for the first three solutions", "Closing date first post on Friday", "The Editor's decision is final."]
PREAMBLE = ["Each answer is a word of five", "letters. Punctuation may mislead."]
TEXT = "Each answer is a word of five letters. Punctuation may mislead."


def run(rows_by_reader, crop_rows=None, third=None, why=None):
    readings = [(k, page(rows), LISTS) for k, rows in rows_by_reader.items()]
    crop = (lambda box: page(crop_rows)) if crop_rows is not None else None
    return gp.preamble(readings, crop, why, third)


same = NOTICE + PREAMBLE
assert run({"en5": same, "times": same, "ch": same}) == TEXT
assert run({"en5": same, "ch": same}, same) == TEXT

# The two RapidOCR models agreeing against Tesseract's other real word is no agreement.
other = NOTICE + [PREAMBLE[0].replace("five", "fine"), PREAMBLE[1]]
assert run({"en5": same, "ch": same}, other) is None
# Two engines against one RapidOCR model: the words they share stand.
assert run({"en5": other, "ch": same}, same) == TEXT
# A line a RapidOCR model ran together is the same words.
glued = NOTICE + ["Each answer is a word of five", "letters.Punctuation may mislead."]
assert run({"en5": same, "ch": glued}, same) == TEXT

# No notice over the rows: nothing says where the preamble starts.
assert run({"en5": PREAMBLE, "ch": PREAMBLE}, PREAMBLE) is None
# A text that opens on a lower-case word lost its first lines; a notice alone has no preamble.
low = NOTICE + ["each answer is a word of five", "letters. Punctuation may mislead."]
assert run({"en5": low, "ch": low}, low) is None
assert run({"en5": NOTICE, "ch": NOTICE}, NOTICE) is None
# A lone I beside a figure is the figure 1 (clue_text.one_beside_figure).
paired = NOTICE + ["Diagonals (I and 7). Each is a word."]
assert run({"en5": paired, "ch": paired}, paired) == "Diagonals (1 and 7). Each is a word."
# A figure in brackets that may be a letter, with no figure beside it, is not filed.
amb = NOTICE + ["Diagonals (I and O). Each is a word."]
assert run({"en5": amb, "ch": amb}, amb) is None

# The closing date alone ends the notice when the page prints no "decision is final".
dated = NOTICE[:2] + PREAMBLE
assert run({"en5": dated, "ch": dated}, dated) == TEXT

# A word hyphenated over a line end is whole.
split = NOTICE + ["Each answer is a word of five let-", "ters. Punctuation may mislead."]
assert run({"en5": split, "ch": split}, split) == TEXT

# A misread Tesseract word (no dictionary word) gives way to the RapidOCR readings' word, which loses nothing.
misread = NOTICE + ["Each answcr is a word of five", PREAMBLE[1]]
assert run({"en5": same, "ch": same}, misread) == TEXT
# A third reader breaks a tie the two engines leave: two of three agreeing word for word; unanswered, no text.
asked = {}
assert run({"en5": same, "ch": same}, other, third=lambda box: TEXT) == TEXT
assert run({"en5": same, "ch": same}, other, third=lambda box: None, why=asked) is None and asked["asked"]

# The closing date's weekday on a row of its own belongs to the notice.
tail = [NOTICE[0], "Closing date first post on", "Wednesday, May 1"] + PREAMBLE
assert run({"en5": tail, "ch": tail}, tail) == TEXT

# The print's curly quotes.
assert quotes.typeset("Thus' Hardy's strange tale' would") == "Thus ‘Hardy’s strange tale’ would"
assert quotes.typeset("The 'tis reckoned") == "The ’tis reckoned"
assert quotes.typeset("Morse--the code") == "Morse—the code"
print("ok")
