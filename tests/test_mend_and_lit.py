#!/usr/bin/env python3
# annotate_check.mend_and_lit: a clue whose `def` is the whole clue its wordplay is built from gets
# `"andLit": true` (the first check refused it as wordplay inside the definition, 12-10); any other is left.
#
#     python3 tests/test_mend_and_lit.py
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import annotate_check as C

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def run(clue, answer, model):
    entry = {"number": 1, "direction": "down", "clue": {"text": clue, "enumeration": str(len(answer))},
             "solution": answer}
    with tempfile.TemporaryDirectory() as d:
        puzzle = Path(d) / "independent-2028.json"
        puzzle.write_text(json.dumps({"id": "independent-2028", "entries": [entry]}), encoding="utf-8")
        pending = Path(d) / "pending.json"
        pending.write_text(json.dumps({"1-down": model}), encoding="utf-8")
        changed = C.mend_and_lit(puzzle, pending)
        return changed, json.loads(pending.read_text(encoding="utf-8"))["1-down"]


DOG = "Dog in foreign parts?"
WP = "ana<foreign parts>([Dog in])"
ch, a = run(DOG, "DINGO", {"def": DOG, "wp": WP})
check("def the whole clue, wordplay of its words: flagged", ch == ["1-down"] and a.get("andLit") is True)
ch, a = run(DOG, "DINGO", {"def": "Dog in foreign parts", "wp": WP})
check("the closing mark does not matter", ch == ["1-down"] and a.get("andLit") is True)
ch, a = run(DOG, "DINGO", {"def": "Dog", "wp": WP})
check("a def of part of the clue stays refused", ch == [] and "andLit" not in a)
ch, a = run("HIJKLMNO", "WATER", {"def": "HIJKLMNO", "wp": 'rebus([HIJKLMNO], "H to O")'})
check("a leaf that is the whole clue is no &lit", ch == [] and "andLit" not in a)
ch, a = run("Neat drink?", "SPRUCEBEER", {"def": "Neat drink?", "wp": "cd([Neat drink?])"})
check("a cryptic definition is left", ch == [] and "andLit" not in a)
ch, a = run(DOG, "DINGO", {"def": DOG, "wp": "ana<foreign parts>([Dog"})
check("a wp that does not parse is left to the apply", ch == [] and "andLit" not in a)

raise SystemExit(1 if fails else 0)
