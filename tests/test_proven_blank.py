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
import fetch_puzzle as F
import puzzle_paths
import shape_queue

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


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

# The annotation write itself files it: a whole grid off the corpus, its 22a blank again as the solve left it.
tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp                             # the view and the _ann file, away from the real tools/
shape_queue.PATH = tmp / "none.json"      # not the live re-annotation list
held = F.read_puzzle_file(puzzle_paths.find("cryptic-20506"))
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
written = F.read_puzzle_file(path)
light = next(e for e in written["entries"] if S.entry_id(e) == "22-across")
check("landing the hint files the answer in the same write",
      light.get("solution") == "ERIC" and "partial" not in written["solutions"])
check("the filed light's hint still proves it, its spelling now derived",
      "spelling" not in light["annotation"] and S.hint_proves(written, "22-across", "ERIC", "him"))

sys.exit(1 if fails else 0)
