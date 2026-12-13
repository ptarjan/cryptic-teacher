#!/usr/bin/env python3
"""tools/azed_puzzles.py: how a post's Azed-style counts read."""
import sys

import _path  # puts tools/ on sys.path
import azed_puzzles as az


def check(cond, msg):
    if not cond:
        print("FAIL", msg)
        sys.exit(1)


def bare(text):
    return az.FIGURE_WORDS.sub(r"(\1)", text)


# The paper's spelling notes after the count are dropped, the word count kept for the clue.
check(bare("Sheltering abroad (6, 3 words, apostrophe)") == "Sheltering abroad (6)", bare("Sheltering abroad (6, 3 words, apostrophe)"))
check(bare("Umbellifer run dry (8, apostrophe)") == "Umbellifer run dry (8)", "apostrophe note")
check(bare("Of the spleen (6, hyphen)") == "Of the spleen (6)", "hyphen note")
check(bare("Giving way (9, 2 words, hyphen and apostrophe)") == "Giving way (9)", "two notes")
check(bare("Plain (7)") == "Plain (7)", "a bare count is untouched")
m = az.FIGURE_WORDS.search("Extract (10, 2 words)")
check(m.group(1) == "10" and m.group(2) == "2", "the old form still reads")
check(az.FIGURE_WORDS.search("Umbellifer (8, apostrophe)").group(2) is None, "no word count in a bare note")
print("ok   azed puzzles")
