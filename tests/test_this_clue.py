#!/usr/bin/env python3
# `answerIsThis` (tools/this_clue.py): "this" stands for the answer, the word after it defines it, and the clue says what the
# answer turns into. Only there may a solve's definition stand mid-clue, and only where the letters prove it; a hint that
# claims it falsely is refused. The clues are made up, but for the ones where the answer loses letters.
#
#     python3 tests/test_this_clue.py
import _path  # puts tools/ on sys.path
import json
import os
import subprocess
import sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import annotation
import apply_solution
import puzzle_schema
import this_clue
import validate_annotations
import wordplay
from _check import got_want_below as same, fails

CLUES = {   # clue, answer, definition, wordplay back to the answer
    "taken in": ("Eating bread this fruit becomes a weapon", "PEAR", "fruit", "del<Eating>([a weapon]SPEAR, [bread]S)"),
    "taken in by a pick": ("Head of state with this relish is a warning", "CREAM", "relish", "del<with>([a warning]SCREAM, first<Head of>([state]))"),
    "turned": ("Going back these vessels are a blemish", "TOPS", "vessels", "rev<Going back>([a blemish]SPOT)"),
    "shuffled": ("Upset this listener gets a period", "EAR", "listener", "ana<Upset>([a period]ERA)"),
    "at its heart": ("Brer Rabbit creator takes this lesson to heart", "LERE", "lesson", "middle<to heart>([Brer Rabbit creator]UNCLEREMUS)"),
}


def light(text, answer):
    return {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": len(answer),
            "clue": {"text": text, "enumeration": str(len(answer))}, "solution": answer}


def solved(text, answer, definition, wp=None):
    """The refusals of a solve that gives `definition` for `answer`, and `wp` as its "answerIsThis"."""
    p = {"id": "x-1", "entries": [light(text, answer)]}
    return apply_solution.check_definitions(p, {"1-across": definition}, answers={"1-across": answer},
                                            this={"1-across": wp} if wp else None)


for name, (text, answer, definition, wp) in CLUES.items():
    same(f"{name}: the proof lets the definition stand", solved(text, answer, definition, wp), [])
    same(f"{name}: without it the definition is refused as ever", ["sits in the middle" in w for w in solved(text, answer, definition)], [True])
    same(f"{name}: ... and the refusal says how to prove it", ["answerIsThis" in w for w in solved(text, answer, definition)], [True])

# an anagram that takes letters in, the other word printed in the clue
FACES = ("Dearth could make this warmth without extra day", "HEAT", "warmth", "comp<could make><without>([Dearth], [extra day]DR)")
same("comp: the printed word less the letters named is the answer, shuffled", solved(*FACES), [])

TEXT, ANSWER, DEF, WP = CLUES["taken in"]
for name, args, says in (
        ("letters that do not make the other word", (TEXT, "PEAT", DEF, WP), "not proved"),
        ("another word that is no word", (TEXT, ANSWER, DEF, "del<Eating>([a weapon]PEARS + [x]Q, [bread]S)"), "not proved"),
        ("a non-word of the right letters", (TEXT, ANSWER, DEF, "del<Eating>([a weapon]PEQAR, [bread]Q)"), "PEQAR is no word"),
        ("letters no clue word gives", (TEXT, ANSWER, DEF, "del<Eating>([a weapon]SPEAR, S)"), "comes from words of the clue"),
        ("no word that says what is done", (TEXT, ANSWER, DEF, "del([a weapon]SPEAR, [bread]S)"), "no word of the clue is named"),
        ("a wordplay that builds the answer", ("Eating this fruit, a father: ear", ANSWER, "fruit", "[a father]PE + [ear]AR"), "from the other word back"),
        ("a word left over", ("Eating bread this fruit becomes a purple weapon", ANSWER, DEF, "del<Eating>([weapon]SPEAR, [bread]S)"), "accounts for purple"),
        ("a definition that does not follow \"this\"", ("Eating bread this rotten fruit becomes a weapon", ANSWER, DEF, WP), "straight"),
        ("no \"this\" at all", ("Eating bread, a fruit becomes a weapon", ANSWER, DEF, WP), "straight"),
        ("no wordplay but a claim", (TEXT, ANSWER, DEF, True), "from the other word back")):
    got = solved(*args)
    same(f"refused: {name}", [("not proved" in w and says in w) for w in got], [True])
same("a definition after \"this\" with no claim is refused", len(solved("Taking a bus this waitress is late", "NIPPY", "waitress")), 1)
HEART = ("Brer Rabbit creator takes this lesson to heart", "lesson")
for name, answer, wp, why in (
        ("not in the middle", "CLER", "middle<to heart>([Brer Rabbit creator]UNCLEREMUS)", "CLER"),
        ("in no known word", "LERE", "middle<to heart>([Brer Rabbit creator]UNSLEREMUS)", "no word of the lexicon"),
        ("no word for the heart", "LERE", "middle<takes>([Brer Rabbit creator]UNCLEREMUS)", "heart"),
        ("words left over", "LERE", "middle<to heart>([Rabbit creator]UNCLEREMUS)", "accounts for Brer")):
    got = this_clue.fill_fault(*HEART, wp, answer)
    same(f"at its heart, {name}: {got}", why in (got or ""), True)
same("the hint of how is not given where no \"this\" stands before it", ["answerIsThis" in w for w in solved(
    "Eating bread, a fruit becomes a weapon", ANSWER, DEF)], [False])
same("a definition at an end needs no proof", solved("Fruit eating bread is a weapon", ANSWER, "Fruit"), [])


# the hint: the same proof, of the stored tree
def hint(text, answer, definition, wp, **more):
    p = {"id": "x-1", "dimensions": {"cols": 9, "rows": 9}, "entries": [light(text, answer)]}
    told = {"def": definition, "wp": wp, "notes": {}, "answerIsThis": True, "explanation": {"definitionFit": "f"}, **more}
    p["entries"][0]["annotation"] = annotation.from_model(told, p["entries"][0], p)
    return p


p = hint(TEXT, ANSWER, DEF, WP)
same("the hint keeps the key", p["entries"][0]["annotation"].get("answerIsThis"), True)
same("... and gives it back to a run that mends it", annotation.to_model(p["entries"][0]["annotation"]).get("answerIsThis"), True)
same("a true claim has no fault", this_clue.problems(p), [])
same("the validator asks it", [e for e in validate_annotations.validate_puzzle(puzzle_schema.order(p))[1] if "not proved" in e], [])
false = hint("A weapon losing bread is fruit", ANSWER, "fruit", "del<losing>([A weapon]SPEAR, [bread]S)")
same("a claim on an ordinary clue is an error", [e.count("not proved") for e in validate_annotations.validate_puzzle(
    puzzle_schema.order(false))[1] if "answerIsThis" in e], [1])
del false["entries"][0]["annotation"]["answerIsThis"]
same("... and the same hint without it is none", [e for e in validate_annotations.validate_puzzle(puzzle_schema.order(false))[1]
                                                 if "answerIsThis" in e], [])
altered = hint(TEXT, ANSWER, DEF, WP)
altered["entries"][0].update(solution="REAP", alteration={"from": ANSWER, "steps": [{"op": "anagram"}]})
same("an altered light is proved by the word its clue leads to", this_clue.problems(altered), [])
try:
    hint(TEXT, "PEAT", DEF, WP)
    same("a wordplay that does not give the answer is refused before it", "taken", "refused")
except wordplay.WordplayError:
    same("a wordplay that does not give the answer is refused before it", True, True)

# the answer loses letters: real clues, the lost ones written bare
CELL = ("If beheaded this room would measure very little", "CELL", "room", "C +<If beheaded> [measure very little]ELL")
FIEND = ("If this monster were heartless he would be rather a discovery", "FIEND", "monster", "ins<were heartless>([discovery]FIND, E)")
RIPPLING = ("Short of 50 this wave-motion is top-hole", "RIPPLING", "wave-motion", "ins<Short of>([top-hole]RIPPING, [50]L)")
# the blocks are the clue's own words: a bare lost letter is none, a lost letter the clue names ("50") is one like any piece
for name, clue, blocks in (("off an end", CELL, ["measure very little"]), ("out of the middle", FIEND, ["discovery"]),
                           ("a named letter", RIPPLING, ["top-hole", "50"])):
    same(f"lost {name}: the proof lets the definition stand", solved(*clue), [])
    p = hint(*clue)
    same(f"lost {name}: the hint proves too", this_clue.problems(p), [])
    seen = annotation.view(p["entries"][0]["annotation"], p["entries"][0], p)
    same(f"lost {name}: the page is told", (seen.get("answerIsThis"), "deletion" in seen["type"]), (True, True))
    same(f"lost {name}: no bare lost letter is a block", [b.get("clueFragment") for b in seen["blocks"]], blocks)

TEXT_C, CELL_A, ROOM, WP_C = CELL
for name, args in (
        ("an end loss the clue does not say", (TEXT_C, CELL_A, ROOM, "C + [measure very little]ELL")),
        ("words that take the other end", (TEXT_C.replace("beheaded", "curtailed"), CELL_A, ROOM,
                                          "C +<If curtailed> [measure very little]ELL")),
        ("an end word for letters out of the middle", (FIEND[0].replace("heartless", "beheaded"), "FIEND", "monster",
                                                       "ins<were beheaded>([discovery]FIND, E)")),
        ("letters that do not make the answer", (TEXT_C, CELL_A, ROOM, "D +<If beheaded> [measure very little]ELL")),
        ("a named letter the words do not name", (RIPPLING[0].replace("50", "5"), "RIPPLING", "wave-motion",
                                                  "ins<Short of>([top-hole]RIPPING, [5]L)")),
        ("what is left is no word", ("Behead this garment and you get a car", "TUNIC", "garment", "T +<Behead> [a car]UNIC")),
        ("a word left over", (TEXT_C.replace("very", "very purple"), CELL_A, ROOM,
                              "C +<If beheaded> [measure very little]ELL"))):
    try:
        got = solved(*args)
    except wordplay.WordplayError:
        got = ["not proved"]
    same(f"lost, refused: {name}", [("not proved" in w or "sits in the middle" in w) for w in got], [True])

# the page says what "this" is, on such a clue alone
says = subprocess.run(["grep", "-c", "ann.answerIsThis", "web/app/ladder.js"], capture_output=True, text=True).stdout.strip()
same("the definition rung asks the key", json.loads(says or "0") >= 1, True)

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
