#!/usr/bin/env python3
# Answers entered, rearranged, at one another's lights (Listener 3864, "Witness Protection": SHAM is MASH at 10 down):
# the anagram step's `at` says where, and the word there, the round the lights make and the grant are all checked.
import copy

import _path  # puts tools/ on sys.path
import puzzle_integrity as pi
from _check import want_got_args as check, fails

WORDS = {"1-across": ("SHAM", "TASTE"), "2-across": ("STATE", "RATE"), "3-across": ("TEAR", "MASH")}
GRANT = {"grants": ["replacedWord"], "words": "deduce how to enter their answers"}


def puzzle(steps=None, **top):
    froms, fill = {i: w[0] for i, w in WORDS.items()}, {i: w[1] for i, w in WORDS.items()}
    p = {"id": "listener-1", "preamble": "Solvers must deduce how to enter their answers.", "preambleGrants": [GRANT],
         "entries": [{"number": int(i[0]), "direction": "across", "length": len(w), "position": {"x": 0, "y": int(i[0])},
                      "clue": {"text": "A clue"}, "solution": w} for i, w in fill.items()], **top}
    for e in p["entries"]:
        i = f"{e['number']}-across"
        e["alteration"] = {"from": froms[i], "steps": (steps or pi.moved_steps(p, fill, froms))[i]}
    return p


def said(p, change=None):
    p, flags = copy.deepcopy(p), []
    if change:
        change(p, p["entries"])
    pi.check_alterations(p, flags)
    return "; ".join(why for _, _, why in flags)


P = puzzle()
check("each answer finds its light", ["3-across", "1-across", "2-across"], [pi.moved_to(e) for e in P["entries"]])
check("the first answer's steps", [{"op": "anagram", "gives": "MASH", "at": "3-across"}, {"op": "replacement"}],
      P["entries"][0]["alteration"]["steps"])
check("the round stands", "", said(P))
step = lambda e, n=0: e[n]["alteration"]["steps"][0]
for what, change, want in (
        ("a light that holds another word", lambda p, e: step(e).update(at="2-across"), "which holds RATE"),
        ("a word that is no anagram", lambda p, e: (step(e).update(gives="MAST"), e[2].update(solution="MAST")), "does not turn SHAM into MAST"),
        ("its own light", lambda p, e: step(e).update(at="1-across"), "no other entry"),
        ("no such light", lambda p, e: step(e).update(at="9-down"), "no other entry"),
        ("a light whose answer stays", lambda p, e: e[2].pop("alteration"), "goes nowhere else"),
        ("no replacement after it", lambda p, e: e[0]["alteration"]["steps"].pop(), "last step but one"),
        ("no grant", lambda p, e: p.update(preambleGrants=[]), "does not say the answer is replaced")):
    got = said(P, change)
    check(f"refused: {what}", True, want in got or got)

froms, fill = {i: w[0] for i, w in WORDS.items()}, {i: w[1] for i, w in WORDS.items()}
check("one answer left over, and none is read so", {}, pi.moved_steps(P, fill, {**froms, "3-across": "TEARS"}))
check("nor without the grant", {}, pi.moved_steps({**P, "preambleGrants": []}, fill, froms))
check("nor where an answer fits two lights", {}, pi.moved_steps(
    P, {"1-across": "TASTE", "2-across": "TEATS", "3-across": "MASH"}, {"1-across": "STATE", "2-across": "SHAM", "3-across": "STATE"}))
check("an unaltered answer is no part of it", {}, pi.moved_steps(P, fill, dict(fill)))

if fails:
    raise SystemExit(len(fails))
print("all moved answer checks passed")
