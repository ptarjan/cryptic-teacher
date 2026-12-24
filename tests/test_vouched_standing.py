#!/usr/bin/env python3
# A held answer an annotation stands behind (vouched_held) is kept by a reading that lacks the light or reads it one
# letter otherwise (ftcryptic-12689: BITTER read JITTER, WAITER read WATTER, each dropping its hint); a really
# different word is still taken, a light with no annotation changes as ever, and the whole-file replace
# (keep_held_annotations) gives the one-letter word back too.
#
#     python3 tests/test_vouched_standing.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as archive

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def entry(number, direction, x, y, word, note=None):
    e = {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(word),
         "clue": {"text": f"clue {number}", "enumeration": str(len(word))}, "solution": word}
    if note:
        e["annotation"] = {"wordplay": {"op": "charade", "parts": [word]}, "definition": "cold"}
    return e


def puzzle():
    # 1A BITTER across at (0,0), hinted; 1D BAT down from its B and 2D RAT down from its R; 3A OAK alone, unhinted.
    return {"id": "ftcryptic-1", "number": 1, "date": "2000-01-01", "dimensions": {"cols": 6, "rows": 5},
            "source": {"publisher": "FT", "retrievedFrom": "newspaper", "acquiredBy": archive.TOOL,
                       "acquiredOn": "2026-01-01", "gridOrigin": "published", "url": "https://archive.org/details/x"},
            "solutions": {"origin": "published"},
            "entries": [entry(1, "across", 0, 0, "BITTER", note=True), entry(1, "down", 0, 0, "BAT"),
                        entry(2, "down", 5, 0, "RAT"), entry(3, "across", 0, 4, "OAK")]}


def reading(**words):
    r = copy.deepcopy(puzzle())
    for e in r["entries"]:
        k = f"{e['number']}-{e['direction']}"
        if k in words:
            e["solution"] = words[k]
        e.pop("annotation", None)
    return r


def at(p, k):
    return next(e for e in p["entries"] if f"{e['number']}-{e['direction']}" == k)


# One letter off: kept, with its annotation.
held, clash = puzzle(), {}
changed = archive.merge_answers(held, reading(**{"1-across": "JITTER"}), conflicts=clash)
check("BITTER stands against JITTER", at(held, "1-across")["solution"] == "BITTER" and not changed)
check("its annotation stays", bool(at(held, "1-across").get("annotation")))
check("the clash is noted as held", clash.get("1-across") == {"held": "BITTER", "read": "JITTER", "took": "held"})

# The reading lacks the light: not dropped, even with a reread.
held = puzzle()
r = reading()
at(r, "1-across")["solution"] = None
archive.merge_answers(held, r, reread=True)
check("a reread that lacks the light keeps BITTER", at(held, "1-across")["solution"] == "BITTER"
      and bool(at(held, "1-across").get("annotation")))

# A crossing reading that would put the J in is refused (the one-letter reading of 1A beside it, or with 1A absent).
held = puzzle()
archive.merge_answers(held, reading(**{"1-across": "JITTER", "1-down": "JAT"}))
check("a crossing JAT is refused", at(held, "1-down")["solution"] == "BAT" and at(held, "1-across")["solution"] == "BITTER")
held = puzzle()
r = reading(**{"1-down": "JAT"})
at(r, "1-across")["solution"] = None
archive.merge_answers(held, r)
check("a crossing JAT is refused when the reading lacks 1A", at(held, "1-down")["solution"] == "BAT"
      and at(held, "1-across")["solution"] == "BITTER")

# A really different word is still taken (annotation gone with the answer), the conflict recorded.
held, clash = puzzle(), {}
changed = archive.merge_answers(held, reading(**{"1-across": "LETTER", "1-down": "LAT"}), conflicts=clash)
check("LETTER replaces BITTER", at(held, "1-across")["solution"] == "LETTER" and "1-across" in changed)
check("its annotation went with it", not at(held, "1-across").get("annotation"))
check("the clash is noted as read", clash.get("1-across") == {"held": "BITTER", "read": "LETTER", "took": "read"})

# A light with no annotation changes as before.
held = puzzle()
changed = archive.merge_answers(held, reading(**{"3-across": "OAT"}))
check("an unhinted light still changes", at(held, "3-across")["solution"] == "OAT" and changed == {"3-across": "OAT"})

# The whole-file replace: the reading's one-letter word goes back, its annotation with it; a crossing light that
# read the J goes back to the held word.
held = puzzle()
new = reading(**{"1-across": "JITTER", "1-down": "JAT", "3-across": "OAT"})
back = archive.keep_vouched_answers(new, held)
archive.keep_held_annotations(new, held)
check("a whole-file reading gives BITTER back", back == ["1-across"] and at(new, "1-across")["solution"] == "BITTER")
check("and the annotation", bool(at(new, "1-across").get("annotation")))
check("the crossing JAT goes back to BAT", at(new, "1-down")["solution"] == "BAT")
check("an unhinted light of the reading stands", at(new, "3-across")["solution"] == "OAT")
new = reading(**{"1-across": "LETTER"})
check("a really different word is left in a whole-file reading",
      archive.keep_vouched_answers(new, puzzle()) == [] and at(new, "1-across")["solution"] == "LETTER")

# A word a solve set aside as a misread (solutions.setAside), read again, is not put back; another word answers
# the light, which is then hinted like any other.
def set_aside():
    """puzzle() as a model's solve that left 3-across blank, the scan's OAT set aside."""
    p = puzzle()
    p["solutions"] = {"origin": "model", "model": "test", "date": "2026-12-24", "check": "4 entries",
                      "partial": ["3-across"], "setAside": {"3-across": "OAT"}}
    light = at(p, "3-across")
    del light["solution"]
    light["annotationWithheld"] = {"why": "misread", "clue": light["clue"]["text"]}
    return p


for name, keep in (("a merge", False), ("a blanks-only merge", True)):
    held = set_aside()
    changed = archive.merge_answers(held, reading(**{"3-across": "OAT"}), keep=keep)
    check(f"{name} leaves the light blank on the misread again",
          not at(held, "3-across").get("solution") and "3-across" not in changed)

held = set_aside()
changed = archive.merge_answers(held, reading(**{"3-across": "OAK"}))
check("another reading answers it and lifts the withholding",
      at(held, "3-across").get("solution") == "OAK" and "annotationWithheld" not in at(held, "3-across"))

held = set_aside()
at(held, "3-across")["solution"] = "OAK"
archive.merge_answers(held, reading(**{"3-across": "OAT"}), reread=True)
check("an answer since proven stands against the misread", at(held, "3-across")["solution"] == "OAK")

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
