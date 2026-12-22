#!/usr/bin/env python3
# A linked answer's hint is filed on its leader. Correcting another of its lights drops that hint where it no longer
# checks against the new full answer (answer_typo.drop_stale_linked), which puts the leader back in the annotate
# backlog without a write to the re-annotation list, and a grade judges such a light by the leader's hint
# (answer_typo.blind_typos through hint_proves_held).
#
#     python3 tests/test_stale_linked_hint.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import answer_typo
import fetch_puzzle
import file_archive_org_puzzles as archive
import hand_answers
import shape_queue
import sharded_table

tmp = Path(tempfile.mkdtemp())
listed = shape_queue.stamp()
(tmp / "data").mkdir()
fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def due(held):
    """The clue ids the annotate backlog waits on."""
    return [cid for cid, _ in fetch_puzzle.unannotated(held)]


def entry(number, direction, x, y, word, text="See 1 down"):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(word),
            "clue": {"text": text}, "solution": word}


def puzzle(word="WEAR", fodder="Too far-we", crossing=None, extra=()):
    # 1D FOOT + 2A `word`, one linked answer hinted on 1D; `crossing` starts down from 2A's first cell.
    lead = entry(1, "down", 0, 0, "FOOT", f"{fodder} must change shoes")
    lead["clue"]["enumeration"] = "8"
    lead["group"] = ["1-down", "2-across"]
    lead["annotation"] = {
        "definitions": [{"text": "shoes", "at": lead["clue"]["text"].index("shoes")}],
        "wordplay": {"op": "anagram", "indicators": [{"text": "must change"}], "parts": [{"words": fodder, "at": 0}]}}
    entries = [lead, entry(2, "across", 0, 5, word), *extra]
    if crossing:
        entries.append(entry(3, "down", 0, 5, crossing, "clue 3"))
    return {"id": "ftcryptic-1", "number": 1, "date": "2000-01-01", "dimensions": {"cols": 8, "rows": 8},
            "source": {"publisher": "FT", "retrievedFrom": "newspaper", "acquiredBy": archive.TOOL,
                       "acquiredOn": "2026-01-01", "gridOrigin": "published", "url": "https://archive.org/details/x"},
            "solutions": {"origin": "published"}, "entries": entries}


def merge(held, reading):
    for e in reading["entries"]:
        e.pop("annotation", None)
    archive.merge_answers(held, reading)
    return held


held = merge(puzzle(crossing="NIT"), puzzle("NEAR", crossing="NIT"))
check("a follower's confirmed correction drops the leader's stale hint", "annotation" not in held["entries"][0])
check("which the annotate backlog waits on", "1-down" in due(held))

held = merge(puzzle(fodder="Too far-ne", crossing="NIT"), puzzle("NEAR", crossing="NIT"))
check("a hint that checks against the new answer stays", "annotation" in held["entries"][0])

other = entry(4, "across", 0, 7, "CAT", "clue 4")
held = merge(puzzle(fodder="Too far-ne", extra=[other]), puzzle(fodder="Too far-ne", extra=[{**other, "solution": "COT"}]))
check("a change outside the linked answer leaves its hint, checking or not", "annotation" in held["entries"][0])

# hand_answers: the same.
path = tmp / "ftcryptic-1.json"
path.write_text(json.dumps(puzzle()))
wrote = []
hand_answers.puzzle_paths.find = lambda pid: path
hand_answers.read_puzzle_file = lambda p: json.loads(Path(p).read_text())
hand_answers.write_puzzle_file = lambda p, held: wrote.append(copy.deepcopy(held))
rows = [("ftcryptic-1", 2, "across", "NEAR")]
hand_answers.apply(rows, write=True, replace=True)
check("a hand correction of a follower writes the leader unhinted", bool(wrote)
      and "annotation" not in wrote[0]["entries"][0])


def graded(theirs, **kw):
    """blind_typos on our guess FOOT WEAR against a key printing FOOT `theirs`."""
    held = puzzle(**kw)
    held["solutions"] = {"origin": "model"}
    now = copy.deepcopy(held)
    now["entries"][1]["solution"] = theirs
    filed, standing = answer_typo.blind_typos(now, [("2-across", "WEAR", theirs)], held, data=tmp / "data")
    return now, filed, standing


now, filed, standing = graded("NEAR")
check("a follower the leader's hint proves is the key's typo", filed == [("2-across", "WEAR", "NEAR")] and not standing)
check("our answer and the leader's hint stand", now["entries"][1]["solution"] == "WEAR"
      and "annotation" in now["entries"][0])
check("the row is the follower's", list(sharded_table.load("source_answer_wrong", tmp / "data")) == ["ftcryptic-1/2-across"])

now, filed, standing = graded("NEAR", crossing="NIT")
check("a key a crossing confirms is a miss", not filed and len(standing) == 1)
check("which drops the leader's hint", "annotation" not in now["entries"][0] and "1-down" in due(now))

now, filed, standing = graded("NEAR", fodder="Too far-ne")
check("a hint that spells the key and not our guess is no proof", not filed and "annotation" in now["entries"][0])

check("no run here wrote the re-annotation list", shape_queue.stamp() == listed)

raise SystemExit(1 if fails else 0)
