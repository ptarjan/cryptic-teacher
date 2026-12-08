#!/usr/bin/env python3
# The "Nice clue" mark (tools/nice_clue.py): a joke or pun, a witty definition and no wasted words, or
# a clue whose every word is both definition and wordplay; computed from the stored annotations alone. Three of the four clues Paul approved on sight still
# earn it; NEGLIGENT (aptDefinition false) lost it when answerInScene left the rule on 2026-12-07.
# Four near-misses must not, and the rule's edges are held on made-up annotations. The mark reaches the browser as
# `nice: true` on the annotation (fetch_puzzle.browser_annotation) and is never in a puzzle file.
import _path  # puts tools/ on sys.path
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
import annotation
import fetch_puzzle
import nice_clue

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"want {want!r}, got {got!r}")


# Real clues, as stored: the approved (ROLLING STONES, BUTTERFLY EFFECT, WASP; NEGLIGENT no longer) and
# four that must not be marked (TRUDEAU and CONDITION lack the wit, WIFELY and RAVIOLI are loose).
for row in json.load(open(os.path.join(HERE, "fixtures", "nice-clue.json"), encoding="utf-8")):
    e = row["entry"]
    name = f"{row['id']} {e['solution']}"
    check(f"{name}: the stored annotation carries no mark", False, "nice" in row["annotation"])
    seen = annotation.view(row["annotation"], e, {"id": row["id"], "entries": [e]})
    check(f"{name}: is_nice", row["nice"], nice_clue.is_nice(seen))
    shipped = fetch_puzzle.browser_annotation(seen)
    check(f"{name}: the browser's annotation", row["nice"], shipped.get("nice", False))
    check(f"{name}: the browser gets no features", False, "features" in shipped)

# The rule's edges, on annotations built to cost what each case says.
PAY = {"words": "pay", "gives": "P"}          # a one-letter abbreviation: 0.5


def ann(features, cost=0, **extra):
    out = {"answer": "WASP", "linkWords": [], "wordplay": None, "features": features}
    if cost == .25:
        out["linkWords"] = ["for"]
    elif cost == .5:
        out["wordplay"] = PAY
    elif cost == .75:
        out["linkWords"] = ["procures"]
    return {**out, **extra}


JOKE, APT, SCENE = {"joke": "pun"}, {"aptDefinition": True}, {"answerInScene": False}
cases = [
    ("no features", None, 0, False),
    ("empty features", {}, 0, False),
    ("a joke alone", JOKE, 0, False),
    ("apt and not in the scene, no joke", {**APT, **SCENE}, 0, False),
    ("joke and apt, nothing wasted", {**JOKE, **APT}, 0, True),
    ("joke and not in the scene, apt missing: answerInScene no longer counts", {**JOKE, **SCENE}, 0, False),
    ("joke and apt, answer in the scene", {**JOKE, **APT, "answerInScene": True}, 0, True),
    ("joke, apt false, scene true", {**JOKE, "aptDefinition": False, "answerInScene": True}, 0, False),
    ("joke, answerInScene missing and apt false", {**JOKE, "aptDefinition": False}, 0, False),
    ("joke, answerInScene null", {**JOKE, "answerInScene": None}, 0, False),
    ("joke null", {"joke": None, **APT, **SCENE}, 0, False),
    ("joke and apt, a quarter wasted", {**JOKE, **APT}, .25, True),
    ("joke and apt, half wasted", {**JOKE, **APT}, .5, True),
    ("joke and apt and not in the scene, half wasted", {**JOKE, **APT, **SCENE}, .5, True),
    ("joke and apt, three quarters wasted", {**JOKE, **APT}, .75, False),
    ("all signs, three quarters wasted", {**JOKE, **APT, **SCENE}, .75, False),
]
for name, features, spent, want in cases:
    a = ann(features, spent)
    check(f"{name}: cost", spent, nice_clue.cost(a))
    check(f"{name}: is_nice", want, nice_clue.is_nice(a))
check("a see-clue is never marked", False, nice_clue.is_nice(ann({**JOKE, **APT}, seeClue="1-across")))
check("a withheld clue is never marked", False, nice_clue.is_nice(ann({**JOKE, **APT}, withheld="x")))
check("no annotation", False, nice_clue.is_nice(None))

# An &lit needs neither flag nor thrift; picked letters never earn the mark, unless the clue is a definition.
LIT, HID, SEL, CD, DD = "and_lit", "hidden_word", "letter_selection", "cryptic_definition", "double_definition"
LITTREE = {"op": "anagram", "parts": [{"words": "Herons lie"}], "indicators": [{"text": "all over the place!"}]}
for name, a, want in (
        ("an &lit with no features, loose", ann(None, .75, type=["anagram", LIT]), True),
        ("wordplay that is all inside the definition", ann(None, definitions=[{"text": "Herons lie all over the place!"}],
            wordplay=LITTREE, type=["anagram", LIT]), True),
        ("an &lit in name whose anagram sign is outside it", ann(None, definitions=[{"text": "Herons lie"}],
            wordplay=LITTREE, type=["anagram", LIT]), False),
        ("an &lit that picks letters", ann({**JOKE, **APT}, type=[SEL, LIT]), False),
        ("a withheld &lit", ann(None, type=[LIT], withheld="x"), False),
        ("a witty hidden word", ann({**JOKE, **APT}, type=[HID]), False),
        ("a witty double definition with picked letters", ann({**JOKE, **APT}, type=[DD, SEL]), True)):
    check(name, want, nice_clue.is_nice(a))


# A definition earns it only where clues have other ways to work: not in a puzzle mostly made of definitions.
def puzzle(*types):
    return {"id": "x-1", "entries": [{"annotation": ann({**JOKE, **APT}, type=[t])} for t in types]}


check("two definitions in four are not most", False, nice_clue.mostly_definitions(puzzle(CD, DD, "anagram", "charade")))
check("three in four are", True, nice_clue.mostly_definitions(puzzle(CD, DD, CD, "charade")))
check("a light that only says see another clue is not counted", True, nice_clue.mostly_definitions(
    {"entries": puzzle(CD, DD, "anagram")["entries"] + [{"annotation": {"seeClue": "1-across", "type": []}}]}))
check("a puzzle with no explanations is not", False, nice_clue.mostly_definitions({"entries": [{}]}))
for t, want in ((CD, False), (DD, False), ("charade", True)):
    check(f"a witty {t} among mostly definitions", want, nice_clue.is_nice(ann({**JOKE, **APT}, type=[t]), True))
    check(f"a witty {t} elsewhere", True, nice_clue.is_nice(ann({**JOKE, **APT}, type=[t])))
check("the browser's annotation asks too", False, "nice" in fetch_puzzle.browser_annotation(
    ann({**JOKE, **APT}, type=[CD]), in_mostly_definitions=True))

sys.exit(1 if fails else 0)
