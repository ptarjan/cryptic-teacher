#!/usr/bin/env python3
# annotate_check.mend_wordplay_only: a clue written with a `wp` and no `def` whose wordplay covers
# every clue word gets `"wordplayOnly": true` (the first check said "missing annotation field
# 'definitions'" for these, 145 sessions on 12-02); a clue with a word left over is left alone.
#
#     python3 tests/test_mend_wordplay_only.py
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


def run(clue, model, DATE="1945-05-01"):
    entry = {"number": 1, "direction": "across", "clue": {"text": clue, "enumeration": "7"},
             "solution": "CHASTEN"}
    with tempfile.TemporaryDirectory() as d:
        puzzle = Path(d) / "times-1.json"
        puzzle.write_text(json.dumps({"id": "times-1", "date": DATE, "entries": [entry]}), encoding="utf-8")
        pending = Path(d) / "pending.json"
        pending.write_text(json.dumps({"1-across": model}), encoding="utf-8")
        changed = C.mend_wordplay_only(puzzle, pending)
        return changed, json.loads(pending.read_text(encoding="utf-8"))["1-across"]


ch, a = run("Charles X", {"wp": WP})
check("no def, every word wordplay: flagged", ch == ["1-across"] and a.get("wordplayOnly") is True)
ch, a = run("Charles and X", {"wp": WP})
check("a joiner word left over still flags", ch == ["1-across"] and a.get("wordplayOnly") is True)
ch, a = run("Charles X (two words)", {"wp": WP})
check("a printed '(two words)' hint is not a clue word", ch == ["1-across"] and a.get("wordplayOnly") is True)
ch, a = run("Charles X now", {"wp": WP})
check("an uncovered content word is the run's forgotten def: left", ch == [] and "wordplayOnly" not in a)
ch, a = run("Charles X", {"def": "Charles", "wp": WP})
check("a clue with a def is left", ch == [] and "wordplayOnly" not in a)
ch, a = run("Charles X", {"wp": WP, "definedByPreamble": True})
check("a clue the preamble defines is left", ch == [] and "definedByPreamble" in a and "wordplayOnly" not in a)
ch, a = run("Charles X", {"wp": WP, "wordplayOnly": True})
check("a flag already there is not touched", ch == [] and a == {"wp": WP, "wordplayOnly": True})
ch, a = run("Charles X", {"wp": "[Charles]CHAS + [X]TAN"})
check("a wp that does not give the answer is left to the apply", ch == [] and "wordplayOnly" not in a)
ch, a = run("Charles X", {"wp": WP}, "1950-01-01")
check("a Times 1950 puzzle's profile refuses the flag: not mended", ch == [] and "wordplayOnly" not in a)
ch, a = run("Charles X", {"wp": WP}, "1948-12-31")
check("the last day of the allowed Times band is mended", ch == ["1-across"] and a.get("wordplayOnly") is True)

raise SystemExit(1 if fails else 0)
