#!/usr/bin/env python3
# A reading of the paper's grid does not replace an answer the filed hint spells letter for letter when no other
# light has the new letter (ftcryptic-5273: FOOT WEAR read FOOT NEAR, the hint filed on FOOT, so WEAR itself
# carried none); a change a crossing confirms, or one the hint cannot speak against, is taken as ever.
#
#     python3 tests/test_hint_proves_held.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as archive
import shape_queue

# A reading taken here leaves FOOT's hint stale, which queues it: not on the real list.
shape_queue.PATH = Path(tempfile.mkdtemp()) / "shape_reannotate.json"

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def entry(number, direction, x, y, word, text="See 1 down"):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(word),
            "clue": {"text": text}, "solution": word}


def puzzle(fodder="Too far-we", crossing=None, hint=True):
    # 1D FOOT + 2A WEAR, one linked answer; 2A's first cell is unchecked unless `crossing` starts down from it.
    lead = entry(1, "down", 0, 0, "FOOT", f"{fodder} must change shoes")
    lead["clue"]["enumeration"] = "8"
    lead["group"] = ["1-down", "2-across"]
    if hint:
        lead["annotation"] = {
            "definitions": [{"text": "shoes", "at": lead["clue"]["text"].index("shoes")}],
            "wordplay": {"op": "anagram", "indicators": [{"text": "must change"}],
                         "parts": [{"words": fodder, "at": 0}]}}
    entries = [lead, entry(2, "across", 0, 5, "WEAR")]
    if crossing:
        entries.append(entry(3, "down", 0, 5, crossing, "clue 3"))
    return {"id": "ftcryptic-1", "number": 1, "date": "2000-01-01", "dimensions": {"cols": 8, "rows": 8},
            "source": {"publisher": "FT", "retrievedFrom": "newspaper", "acquiredBy": archive.TOOL,
                       "acquiredOn": "2026-01-01", "gridOrigin": "published", "url": "https://archive.org/details/x"},
            "solutions": {"origin": "published"},
            "entries": entries}


def take(held, **words):
    r = puzzle(crossing="NIT" if len(held["entries"]) > 2 else None, hint=False)
    for e in r["entries"]:
        k = f"{e['number']}-{e['direction']}"
        e["solution"] = words.get(k.replace("-", "_"), e["solution"])
    clash = {}
    changed = archive.merge_answers(held, r, conflicts=clash)
    return held["entries"][1]["solution"], changed, clash


word, changed, clash = take(puzzle(), **{"2_across": "NEAR"})
check("WEAR stands against NEAR: the hint's anagram spells it", word == "WEAR" and "2-across" not in changed)
check("the disagreement is recorded", clash.get("2-across") == {"held": "WEAR", "read": "NEAR", "took": "held"})

word, changed, clash = take(puzzle(crossing="NIT"), **{"2_across": "NEAR"})
check("NEAR is taken where a crossing has its N", word == "NEAR" and changed.get("2-across") == "NEAR")

word, _, _ = take(puzzle(fodder="Too far-ne"), **{"2_across": "NEAR"})
check("NEAR is taken where the hint spells it and not WEAR", word == "NEAR")

word, _, _ = take(puzzle(hint=False), **{"2_across": "NEAR"})
check("NEAR is taken where no hint is filed", word == "NEAR")

raise SystemExit(1 if fails else 0)
