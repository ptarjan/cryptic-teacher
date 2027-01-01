#!/usr/bin/env python3
# A light a solve left blank for a mid-clue definition is answered once its filed hint proves it.
#
#     python3 tests/test_proven_blank.py
#
# cryptic-20506 22a ("Cold anger makes him turn tail") was filed blank because the solve's definition
# "him" sits mid-clue. The annotation run then filed a checked wordplay spelling ERIC, and nothing
# turned it into the solution; a re-solve refused the same definition again (independent-5991 6d).
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import tempfile
from pathlib import Path

import apply_annotations as A
import apply_solution as S
import puzzle_io
import puzzle_paths
import shape_queue
import wordplay
from _check import indented as check, fails


CLUE = "Cold anger makes him turn tail"
HINT = {
    "definitions": [{"text": "him", "at": 17, "note": "the clue says only that a male is wanted"}],
    "wordplay": {
        "op": "reversal",
        "indicators": [{"text": "turn tail", "at": 21, "note": "to turn tail is to face the other way"}],
        "parts": [{"op": "charade", "parts": [
            {"words": "Cold", "at": 0, "gives": "C", "note": "C is the abbreviation for cold, as on a tap"},
            {"words": "anger", "at": 5, "gives": "IRE", "note": "ire is anger"}]}]},
    "spelling": "ERIC",
    "explanation": {"surface": "A man runs away from someone's icy fury.",
                    "walkthrough": "'him' is the whole definition. 'turn tail' reverses the two pieces together.",
                    "definitionFit": "The pronoun stands for a man, and this is a man's name."},
    "features": {"aptDefinition": False, "misdirectedWord": "tail"},
}
PUZZLE = {
    "id": "cryptic-20506", "number": 20506, "date": "1995-06-01",
    "dimensions": {"cols": 15, "rows": 15},
    "source": {"publisher": "The Guardian", "retrievedFrom": "archive.org",
               "acquiredBy": "tools/file_archive_org_puzzles.py", "acquiredOn": "2026-12-04",
               "gridOrigin": "published"},
    "solutions": {"origin": "model", "model": "m", "date": "2026-12-04",
                  "check": "2 entries, 1 crossings, 0 conflicts, 1-across left blank (its definition is mid-clue)",
                  "partial": ["1-across"]},
    "annotatedBy": ["claude-opus-5-5"],
    "entries": [
        {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4,
         "clue": {"text": CLUE, "enumeration": "4"}, "annotation": HINT},
        {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 3, "solution": "EEL",
         "clue": {"text": "Fish seen in wheelhouse", "enumeration": "3"}},
    ],
}


def variant(hint=None, down=None):
    p = copy.deepcopy(PUZZLE)
    if hint is not None:
        p["entries"][0]["annotation"] = hint
    if down is not None:
        p["entries"][1]["solution"] = down
    return p


def refused(puzzle, definition="him", answer="ERIC"):
    """Whether check_definitions still refuses `definition` for 1-across as mid-clue."""
    found = S.check_definitions(puzzle, {"1-across": definition, "1-down": "Fish"}, answers={"1-across": answer})
    return len(found) == 1 and "middle" in found[0]


check("the hint proves its answer", S.hint_proves(PUZZLE, "1-across", "ERIC"))
check("its own mid-clue definition stands", not refused(PUZZLE))
check("another answer is refused", refused(PUZZLE, answer="EMIR"))
check("a different mid-clue definition is refused", refused(PUZZLE, definition="makes"))
check("a wrong crossing refuses it", refused(variant(down="OWL")) and not S.hint_proves(variant(down="OWL"), "1-across", "ERIC"))

bare = {k: v for k, v in HINT.items() if k != "wordplay"}
check("a hint with no wordplay is refused", refused(variant(hint=bare)))
cryptic = {**HINT, "wordplay": {"op": "cryptic", "parts": [{"words": CLUE, "at": 0}]}}
check("a cryptic definition is refused", refused(variant(hint=cryptic)))
wrong = copy.deepcopy(HINT)
wrong["wordplay"]["parts"][0]["parts"][0]["gives"] = "K"
check("a wordplay the checker refuses proves nothing", refused(variant(hint=wrong)))
check("a hint with no spelling proves nothing for a blank light",
      refused(variant(hint={k: v for k, v in HINT.items() if k != "spelling"})))

p = variant()
check("the proven answer is filed", S.file_proven(p) == {"1-across": "ERIC"} and p["entries"][0]["solution"] == "ERIC")
check("solutions.partial and check no longer name it",
      "partial" not in p["solutions"] and p["solutions"]["check"] == "2 entries, 1 crossings, 0 conflicts")
p = variant(down="OWL")
check("a clashing answer is not filed", S.file_proven(p) == {} and p["solutions"] == PUZZLE["solutions"]
      and not p["entries"][0].get("solution"))

two = variant()
two["solutions"]["partial"] = ["1-across", "9-across"]
two["solutions"]["check"] = "c, 1-across, 9-across left blank (its definition is mid-clue)"
two["entries"].append({"number": 9, "direction": "across", "position": {"x": 0, "y": 8}, "length": 4,
                       "clue": {"text": CLUE, "enumeration": "4"}})
S.file_proven(two)
check("another blank light stays listed",
      two["solutions"]["partial"] == ["9-across"]
      and two["solutions"]["check"] == "c, 9-across left blank (its definition is mid-clue)")

# A light the preamble alters before entry is proved by the word its clue builds (Listener 2000 20a, ROSE-RED entered
# OSEED, was solved and left blank): the crossings hold the letters entered, and the alteration is worked out again.
def shortened(frm="ERIC", op="deletion", down="ROE"):
    p = variant(hint={**copy.deepcopy(HINT), "spelling": "RIC"}, down=down)
    p["preamble"] = "One letter is to be omitted from each across answer before entry."
    p["entries"][0].update(length=3, alteration={"from": frm, "steps": [{"op": op}]})
    return p


check("an altered light's hint proves the letters entered", S.hint_proves(shortened(), "1-across", "RIC", "him"))
p = shortened()
check("and they are filed", S.file_proven(p) == {"1-across": "RIC"} and p["entries"][0]["solution"] == "RIC")
check("a wrong crossing refuses them", not S.hint_proves(shortened(down="OWL"), "1-across", "RIC"))
check("so does a word its wordplay does not build", not S.hint_proves(shortened(frm="URIC"), "1-across", "RIC"))
check("and an alteration that does not make them", not S.hint_proves(shortened(op="reversal"), "1-across", "RIC"))


# Listener 2925 34d (IYNX entered IPNX, solved and left blank): the preamble says of twelve clues, and not which, that the
# wordplay builds the letters entered. The hint says whether its own does; where the preamble says it of every clue, it must.
def granted(builds=False, frm="ERIC", down="ROE", **count):
    p = shortened(frm=frm, down=down)
    p["preambleGrants"] = [{"grants": ["buildsEntry"], "words": "One letter is to be omitted", **count}]
    p["entries"][0]["alteration"].update({"builds": "entered"} if builds else {})
    return p


proved = lambda **kw: S.hint_proves(granted(**kw), "1-across", "RIC", "him")
check("a clue may build its answer where only some build the entry", proved(count=1))
check("not where all do", not proved())
check("nor by wordplay for the other word", not proved(count=1, builds=True))
check("nor against a crossing", not proved(count=1, down="OWL"))
check("nor for another answer", not proved(count=1, frm="URIC"))
told = lambda p: S.prove_altered(p, {}, {"1-across": "RIC", "1-down": "ROE"}, {"1-across": "ERIC"}, ["1-across"])
check("the run is told to say which", 'if this one builds ERIC, leave "builds" out' in told(granted(count=1)))
check("and not where all do", "leave" not in told(granted()))


# Listener 2191 46a (LINER entered ELR, solved and left blank): the preamble is scrambled, so its steps are read off the other lights.
def scrambled(frm="ERIC", gives="ERI", ops=("deletion", "move"), others=3, unlike=0):
    p = variant(hint={**copy.deepcopy(HINT), "spelling": "RIE"}, down="ROE")
    p["preamble"] = "Part of each across light is to be econtad in the deremar."
    p["entries"][0].update(length=3, alteration={"from": frm, "steps": [{"op": ops[0], "gives": gives}, {"op": ops[1]}]})
    p["entries"] += [{"number": 20 + i, "direction": "across", "position": {"x": 0, "y": 5 + i}, "length": 3, "solution": "TCA",
                      "clue": {"text": "Pet", "enumeration": "4"}, "alteration": {"from": "CHAT", "steps": [
                          {"op": "deletion", "gives": "CAT"}, {"op": "move" if i < others else "reversal"}]}}
                     for i in range(others + unlike)]
    return p


vouched = lambda **kw: S.hint_proves(scrambled(**kw), "1-across", "RIE", "him")
check("steps the preamble scrambles are shown by the page's other lights", vouched())
check("two other lights are too few", not vouched(others=2))
check("so is half of them", not vouched(unlike=3))
check("a step not true of its words is refused", not vouched(gives="ERC"))
check("so are steps the other lights do not take", not vouched(ops=("deletion", "anagram")))
check("and a word the wordplay does not build", not vouched(frm="ERIN"))
check("the run is told how to file an altered light", '"answer": "RIC" and "alteration": {"from": "ERIC"' in S.prove_altered(
    shortened(), {}, {"1-across": "RIC", "1-down": "ROE"}, {"1-across": "ERIC"}, ["1-across"]))
check("and nothing more of an unaltered one", S.prove_altered(PUZZLE, {}, {"1-across": "ERIC"}, {}, ["1-across"]) == "")

# The annotation write itself files it: a whole grid off the corpus, its 22a blank again as the solve left it.
tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp                             # the view and the _ann file, away from the real tools/
shape_queue.PATH = tmp / "none.json"      # not the live re-annotation list
held = puzzle_io.read_puzzle_file(puzzle_paths.find("cryptic-20506"))
light = next(e for e in held["entries"] if S.entry_id(e) == "22-across")
for key in ("solution", "annotation"):
    light.pop(key, None)
held["solutions"]["partial"] = ["22-across"]
path = tmp / "cryptic-20506.json"
path.write_text(json.dumps(held, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
MODEL = {"def": "him", "wp": "rev<turn tail>([Cold]C + [anger]IRE)", "answer": "ERIC",
         "notes": {"him": HINT["definitions"][0]["note"], "turn tail": HINT["wordplay"]["indicators"][0]["note"],
                   "Cold": "C is the abbreviation for cold, as on a tap", "anger": "ire is anger"},
         "explanation": HINT["explanation"], "features": HINT["features"]}
A.apply(path, {"22-across": MODEL}, by="claude-opus-5-5", only=["22-across"])
written = puzzle_io.read_puzzle_file(path)
light = next(e for e in written["entries"] if S.entry_id(e) == "22-across")
check("landing the hint files the answer in the same write",
      light.get("solution") == "ERIC" and "partial" not in written["solutions"])
check("the filed light's hint still proves it, its spelling now derived",
      "spelling" not in light["annotation"] and S.hint_proves(written, "22-across", "ERIC", "him"))

# A hint is mended with the answer it proves (mephisto-149 7-down, [One]A + ana<scrambled>([minute]MIN + [piece])): landed on
# the blank light it kept its first piece inside the anagram, which the validator refused, and a second check of the same
# hints, on the answered file, mended it and passed.
light = next(e for e in held["entries"] if S.entry_id(e) == "22-across")
light["clue"]["text"] = "Energy I Cr scrambled for him"
SHAPED = {"def": "him", "wp": "ana<scrambled>([Energy]E + [I Cr])", "answer": "ERIC",
          "notes": {"him": HINT["definitions"][0]["note"], "scrambled": "scrambled means jumbled, so the letters are mixed",
                    "Energy": "E is the symbol for energy in physics"},
          "explanation": {**HINT["explanation"], "walkthrough": "'him' is the whole definition."},
          "features": {"aptDefinition": False, "misdirectedWord": "scrambled"}}


def land(wp):
    A.apply(path, {"22-across": {**copy.deepcopy(SHAPED), "wp": wp}}, by="claude-opus-5-5", only=["22-across"])
    return path.read_text(encoding="utf-8")


def tree(text):
    return wordplay.render(next(e for e in json.loads(text)["entries"] if S.entry_id(e) == "22-across")["annotation"]["wordplay"])


path.write_text(json.dumps(held, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
first = land(SHAPED["wp"])
check("a hint that proves its light's answer is mended with it", tree(first) == "[Energy]E + ana<scrambled>([I Cr])")
check("so a second check of the same hint changes nothing", land(SHAPED["wp"]) == first)
path.write_text(json.dumps(held, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
check("a hint already in shape lands as written", tree(land("[Energy]E + ana<scrambled>([I Cr])")) == "[Energy]E + ana<scrambled>([I Cr])")

sys.exit(1 if fails else 0)
