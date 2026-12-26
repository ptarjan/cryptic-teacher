#!/usr/bin/env python3
# gale_jumbo_read.counts_cut takes a leftover count off a clue whose own is known (Jumbos 364, 422 and 235).
#
#     python3 tests/test_jumbo_counts_cut.py
import _path  # puts tools/ on sys.path
import sys

from _check import indented as check, fails
import gale_jumbo_read as jumbo

for text, count, want in (("Face rival - give way being trapped ()", "6", "Face rival - give way being trapped"),
                          ("Humorous style in a new essay (1u)", "10", "Humorous style in a new essay"),
                          ("Situation less inflammatory? (3,234.6)", "3,2,3,4,6", "Situation less inflammatory?"),
                          ("Novel (1984)", "6", "Novel (1984)"),
                          ("Mixed up (anag)", "6", "Mixed up (anag)"),
                          ("War wound (37)", None, "War wound (37)"),
                          ("(37)", "4", "(37)")):
    p = {"entries": [{"clue": {"text": text, "enumeration": count}}, {"clue": None}]}
    jumbo.counts_cut(p)
    got = p["entries"][0]["clue"]["text"]
    check(f"{text!r} -> {got!r}", got == want)
sys.exit(1 if fails else 0)
