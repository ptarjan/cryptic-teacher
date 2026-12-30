#!/usr/bin/env python3
"""Does the og card's own-prose family check ignore words quoted from the clue?

    python3 tests/test_og_prose_family.py

azed-2475 ("... hidden and twisted in so") is an anagram whose fodder piece is
the clue word "hidden" meaning SECRET. The compound-anagram tail quotes it as
“hidden” gives SECRET, and the check read that clue word as the card naming
the hidden-word device, which stopped the whole deploy's card step.
"""
import contextlib
import io
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path

import clue_types
import make_og_card as m
import og_list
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

# Fodder with no A-Z letters (a Greek answer, listener-330) has no words to find in the clue.
# The indicator search then died with IndexError, which stopped every deploy (2026-12-30).
greek = {"clue": {"text": "Word mixed up"},
         "annotation": {"answer": "ΛΟΓΟΣ", "type": ["anagram"], "definitions": [{"text": "Word", "at": 0}],
                        "indicators": [{"text": "mixed up", "for": "anagram"}]}}
real, m.whole_anagram = m.whole_anagram, lambda ann: "ΓΟΛΟΣ"
p = m.plan(greek)
m.whole_anagram = real
check("Greek fodder is dropped, not crashed on", p is not None and p["fodder"] is None)

# Any other card that cannot be made costs that puzzle its card, not the deploy.
real, m.load = m.load, lambda pid, path=None: {}["no entries"]
said = io.StringIO()
with contextlib.redirect_stderr(said):
    row = og_list.card_row(Path("listener-1.json"))
m.load = real
check("a card that cannot be made takes the site card", row == (False, og_list.UNPLANNED))
check("and warns, naming the puzzle and the error",
      said.getvalue().startswith("::warning::") and "listener-1" in said.getvalue()
      and "KeyError" in said.getvalue())
check("its row is never reused",
      og_list.blog_deps(Path("listener-1.json"), row) != og_list.blog_deps(Path("listener-1.json"), row))

print("FAIL" if fails else "ok")
sys.exit(1 if fails else 0)
