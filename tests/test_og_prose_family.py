#!/usr/bin/env python3
"""Does the og card's own-prose family check ignore words quoted from the clue?

    python3 tests/test_og_prose_family.py

azed-2475 ("... hidden and twisted in so") is an anagram whose fodder piece is
the clue word "hidden" meaning SECRET. The compound-anagram tail quotes it as
“hidden” gives SECRET, and the check read that clue word as the card naming
the hidden-word device, which stopped the whole deploy's card step.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path

import clue_types
import make_og_card as m
from _check import indented as check, fails


fam = {"name": "anagram", "label": "Anagram"}


def raises(prose):
    try:
        m.check_prose_stays_in_family(prose, fam, "anagram")
    except RuntimeError:
        return True
    return False


check("a quoted clue word 'hidden' is not the card's own signal",
      not raises("The rest: “hidden” gives SECRET, and <mark class=\"ind\">twisted</mark> says what to do."))
check("the card's own 'hidden' still trips the check",
      raises("The answer is hidden in the clue itself"))

# An answer written in digits has no letters to underline. The span search then matched an
# empty run and died with IndexError, which stopped every deploy (2026-12-28).
try:
    m.hidden_span("Year seen in 1984 book", "1984", "1984")
    refused = False
except SystemExit:
    refused = True
check("a hidden answer of digits is refused, not crashed on", refused)
check("a hidden answer of letters is still found",
      m.hidden_span("Some pest omitted", "pest omitted", "PESTO") == (5, 11))

print("FAIL" if fails else "ok")
sys.exit(1 if fails else 0)
