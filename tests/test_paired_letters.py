#!/usr/bin/env python3
# Letters entered as those a hidden phrase puts above them, and i, j, k multiplied to -1 (tools/paired_letters.py, Listener 3224).
#
#     python3 tests/test_paired_letters.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json

import _path  # puts tools/ on sys.path
import paired_letters as P
import puzzle_integrity
import puzzle_paths
from _check import indented as check, fails

filed = json.loads(puzzle_paths.find("listener-3224").read_text(encoding="utf-8"))


def but(lid, **fields):
    """The faults of the page with one light otherwise."""
    page = copy.deepcopy(filed)
    light = next(e for e in page["entries"] if P.entry_id(e) == lid)
    for key, value in fields.items():
        light.pop(key, None)
        if value is not None:
            light[key] = value
    return "; ".join(P.faults(page))


check("II, JJ, KK and IJK are -1", all(P.simplified(*pair) for pair in (("HIIAHN", "H-1AHN"), ("UJJA", "U-1A"), ("KKYN", "-1YN"), ("AIJK", "A-1"))))
check("no other letters are", not any(P.simplified(*pair) for pair in (("HIJAHN", "H-1AHN"), ("HIIAHN", "HIIAHN"), ("IIKK", "-1-1"), ("AKJI", "A-1"))))
check("the answers give the phrase", "".join(v for _, v in sorted(P.table(filed)[0].items())) == "AJOYFULKNIGHT")
check("the filed page has no fault", P.faults(filed) == [])
check("a letter changed two ways is one", "not entered alike" in but("17-across", solution="KYFO", alteration={"from": "KEMB", "steps": [{"op": "substitution"}]}))
check("so is an answer entered as it stands", "not entered alike" in but("17-across", solution="KEMB", alteration=None))
check("a set has one simplified light", "0 simplified lights" in but(
    "13-across", solution="HIJKAHN", split=None, alteration={"from": "HIJRAHS", "steps": [{"op": "substitution"}]}))
check("a clue is where its set was moved to", "its clue is printed at 30-down" in but("12-across", wordplaySource=None))
moved = P.sources(filed)
check("a set turned a whole number of times keeps its clues", moved["10-down"] is None and moved["9-down"] is None and moved["37-across"] is None)
check("one turned once more has them one on", (moved["12-across"], moved["30-down"], moved["36-across"]) == ("30-down", "36-across", "12-across"))
plain = {"preamble": "Normal.", "entries": filed["entries"]}
check("no other page has any of this", P.faults(plain) == [] and not P.stated(plain)
      and puzzle_integrity.alteration_ops({**plain, "digits": True})["symbol"] is not P.simplified)
print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
