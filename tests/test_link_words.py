#!/usr/bin/env python3
# Does tools/validate_annotations.py refuse a link word that app.js would place
# on top of an indicator or a definition, wholly or in part, and pass one with
# a free copy?
# The placement is app.js placedFragments(), so these are the clues that
# reached the screen with a bought indicator half-erased.
#
#     python3 tests/test_link_words.py
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

from validate_annotations import check_link_word_is_clear_of_other_marks as check

def refused(clue, inds, links, defs=()):
    ann = {"indicators": [{"text": t} for t in inds], "linkWords": list(links),
           "definitions": [{"text": t, "at": clue.index(t)} for t in defs]}
    errors = []
    check("1A", ann, clue, errors)
    return bool(errors)

cases = [
    # everyman-3925 4D: the link ran across the indicator's first word
    ("Rural museum's don's written about twins of old",
     ["written about"], ["'s written"], ["twins of old"], True),
    ("Rural museum's don's written about twins of old",
     ["written about"], ["'s"], ["twins of old"], False),
    # times-29616 6D: wholly inside
    ("Ring on top of the hill", ["on top of"], ["of"], [], True),
    # toughie-3640 1A: the link swallowed the indicator
    ("Detective left loads in front of sergeant",
     ["loads", "front of"], ["in front of"], ["Detective"], True),
    # two copies: the indicator takes one, the link the other
    ("Allied countries in a French article in France, say",
     ["in"], ["in"], ["France, say"], False),
    ("What about dividing strong drink to bring about sleep?",
     ["about", "dividing"], ["to bring about"], ["sleep"], False),
    # azed-2718 1A: an &lit's whole clue is the definition, so it has no link
    ("Vigorously march with pride to end of avenue – and this?",
     ["Vigorously", "end of"], ["with"],
     ["Vigorously march with pride to end of avenue – and this?"], True),
    # the link straddles the definition's edge
    ("Once has to employ canine to break egg", [], ["to break"], ["break egg"], True),
    # trimmed to the part outside, it stands clear
    ("Once has to employ canine to break egg", [], ["to"], ["break egg"], False),
]
bad = 0
for clue, inds, links, defs, want in cases:
    got = refused(clue, inds, links, defs)
    if got != want:
        bad += 1
        print(f"FAIL: {clue!r} link {links} — refused={got}, want {want}")
# The tree says which copy of a repeated indicator signals (<in#2>): the link keeps the other one.
# tls-420 23A, indysunday-1649 25A.
trees = [("Unusual tongue results in defeat in Georgia", "in", "results in", "Unusual tongue"),
         ("Game in which Cucurella's header has Gunners in hell?", "in", "in which", "Game")]
for clue, ind, link, d in trees:
    for at, want in ((clue.rindex(f" {ind} ") + 1, False), (clue.index(f" {ind} ") + 1, True)):
        errors = []
        check("1A", {"indicators": [{"text": ind}], "linkWords": [link], "definitions": [{"text": d, "at": 0}],
                     "wordplay": {"op": "container", "indicators": [{"text": ind, "at": at}], "parts": []}},
              clue, errors)
        if bool(errors) != want:
            bad += 1
            print(f"FAIL: {clue!r} indicator at {at} — refused={bool(errors)}, want {want}")
print(f"{len(cases) - bad}/{len(cases)} link-word cases")
raise SystemExit(1 if bad else 0)
