"""A number printed only to end a slanting light the page lists starts no light, and a small "d" after a cited number turns it down
(Listener 865): what settled_grid and story_clues ask in place of a light under every number (plain script)."""
import sys

import _path  # puts tools/ on sys.path
from _check import indented as check, fails
import settled_grid
import source_rows
import file_typed_pages as typed
import story_clues

ROWS = [".....", ".#.#.", ".....", ".#.#.", "....."]
AT = {(0, 0): 1, (0, 2): 2, (0, 4): 3, (2, 0): 4, (4, 0): 5}
CLUES = {k: ("Made up", "5") for k in ("1-across", "4-across", "5-across", "1-down", "2-down", "3-down")}


def judged(numbers, preamble):
    line = {"id": "listener-9001", "method": "counts", "by": "a person", "evidence": ["the page"], "rows": ROWS,
            "numbers": [[n, y, x] for (y, x), n in numbers.items()]}
    return settled_grid.checked(line, [CLUES, CLUES], preamble=preamble)


listed = "DIAGONALS Each reads downwards: ‘1-6’"
whole, why = judged(AT, "")
check("a grid whose every number starts a light is settled", bool(whole) and not why)
ended = {**AT, (4, 4): 6}
check("a number that starts no light is refused", "do not stand in the first squares" in (judged(ended, "")[1] or ""))
whole, why = judged(ended, listed)
check("but not one the page lists as the end of a slanting light", bool(whole) and whole["lone"] == {6})
check("the page's list excuses no other number", "first squares" in (judged({**ended, (4, 2): 7}, listed)[1] or ""))
check("nor a light with no number", "first squares" in (judged({at: n for at, n in ended.items() if n != 3}, listed)[1] or ""))


def told(story):
    return story_clues.read([story] * 2, [ROWS] * 2, [AT] * 2)


STORY = "Six 1A (5) met a 1D (5) by the 2 (5), and 3 (5) ran. Then 4 (5) sang of 5 (5)."
found, why = told(STORY.replace("1D", "1d"))
check("a small d turns a number that starts two lights down", why is None and bool(found))
check("with no letter the cite stays in doubt", bool(told(STORY.replace("1D", "1"))[1]))
check("a word that opens with d is no way", bool(told(STORY.replace("1D (5)", "1do (5)"))[1]))

# A light named in a sum is no stray letter: the sums themselves say so before puzzle_write has marked the puzzle
# `numeric` ("(s + u - 1)", Listener 1642), and "rev" is a word of theirs; a page of words keeps its letters.
SUMS = ["= (s + u − 1)³", "= P (rev)²", "= q (rev) × 2", "= (B − 10)²", "= 5R²", "= X³", "= (K + 20)²", "= 2(U + Q)"]


def page(texts):
    return {"entries": [{"number": n, "direction": "across", "length": 3, "label": label, "clue": {"text": text}}
                        for n, (label, text) in enumerate(zip("suPQRXBK", texts), 1)]}


check("sums with rev are sums", source_rows.number_clues(page(SUMS)))
check("a light named in one reads as a figure", typed.figures_for_names(page(SUMS))["entries"][0]["clue"]["text"] == "= (2 + 2 − 1)³")
words = page(["Chosen (s is one letter of it)"] * 8)
check("a page of words keeps its letters", typed.figures_for_names(words) == words)

sys.exit(1 if fails else 0)
