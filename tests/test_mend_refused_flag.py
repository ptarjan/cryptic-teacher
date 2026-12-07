#!/usr/bin/env python3
# annotate_check.mend_refused_flag: a clue with a `def` that also carries a flag its style profile
# refuses ("wordplayOnly is not allowed for <source>") loses the flag when the clue then passes
# every check; a clue with no `def`, or one still failing, keeps the refusal.
#
#     python3 tests/test_mend_refused_flag.py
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


WP = "[Charles]CHAS + [X]TEN"


def run(clue, model, date="1960-01-01"):
    entry = {"number": 1, "direction": "across", "clue": {"text": clue, "enumeration": "7"},
             "solution": "CHASTEN"}
    with tempfile.TemporaryDirectory() as d:
        puzzle = Path(d) / "times-1.json"
        puzzle.write_text(json.dumps({"id": "times-1", "date": date, "entries": [entry]}), encoding="utf-8")
        pending = Path(d) / "pending.json"
        pending.write_text(json.dumps({"1-across": model}), encoding="utf-8")
        changed = C.mend_refused_flag(puzzle, pending)
        return changed, json.loads(pending.read_text(encoding="utf-8"))["1-across"]


ch, a = run("Discipline Charles X", {"def": "Discipline", "wp": WP, "wordplayOnly": True})
check("a def beside a refused flag: flag dropped", ch == ["1-across"] and "wordplayOnly" not in a)
ch, a = run("Charles X", {"wp": WP, "wordplayOnly": True})
check("no def: left for the run to find it", ch == [] and a.get("wordplayOnly") is True)
ch, a = run("Discipline Charles X", {"def": "Discipline", "wp": WP, "wordplayOnly": True}, "1945-05-01")
check("a profile that allows the flag is not mended", ch == [] and a.get("wordplayOnly") is True)
ch, a = run("Discipline Charles X", {"def": "Discipline", "wp": "[Charles]CHAS + [X]TAN", "wordplayOnly": True})
check("a clue still failing without the flag is put back as it was", ch == [] and a.get("wordplayOnly") is True)

raise SystemExit(1 if fails else 0)
