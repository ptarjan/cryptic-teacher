#!/usr/bin/env python3
"""tools/azed_puzzles.py: how a post's Azed-style counts read."""
import sys

import _path  # puts tools/ on sys.path
import azed_puzzles as az


def check(cond, msg):
    if not cond:
        print("FAIL", msg)
        sys.exit(1)


def note(text):
    return az.SPELLING_NOTE.sub(r"(\1\2)", text)


# The paper's spelling notes after the count are dropped, the word count kept for FIGURE_WORDS.
check(note("Sheltering abroad (6, 3 words, apostrophe)") == "Sheltering abroad (6, 3 words)", note("Sheltering abroad (6, 3 words, apostrophe)"))
check(note("Umbellifer run dry (8, apostrophe)") == "Umbellifer run dry (8)", "apostrophe note")
check(note("Of the spleen (6, hyphen)") == "Of the spleen (6)", "hyphen note")
check(note("Giving way (9, 2 words, hyphen and apostrophe)") == "Giving way (9, 2 words)", "two notes")
check(note("Plain (7)") == "Plain (7)" and note("Extract (10, 2 words)") == "Extract (10, 2 words)", "other counts are untouched")
m = az.FIGURE_WORDS.search(note("Extract (10, 2 words, hyphen)"))
check(m.group(1) == "10" and m.group(2) == "2", "the word count still reads")
print("ok   azed puzzles")
