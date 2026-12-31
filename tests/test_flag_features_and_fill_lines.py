#!/usr/bin/env python3
# Three first-check failures of the 12-07 burn review:
#  * annotate_check.mend_flag_features: a wordplayOnly / definedByPreamble clue written with no explanation
#    or feature keys gets `features: {}` ("N clue(s) missing features", 576 of 580 clues);
#  * annotate_check.write_view names the flags a puzzle's style profile allows (`flagsAllowed`), so a run
#    on any other puzzle never sets wordplayOnly ("is not allowed for", 278 sessions);
#  * apply_solution.read_fill takes `id|ANSWER|definition` lines, the shape runs built with a refused
#    `python3 -c` dict comprehension ("Brace expansion", 82 sessions).
#
#     python3 tests/test_flag_features_and_fill_lines.py
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import annotate_check as C
import apply_solution as A
import style_profile
from _check import indented as check, fails
from _draft import step


WP = "[Charles]CHAS + [X]TEN"


def mend(model):
    with tempfile.TemporaryDirectory() as d:
        pending = Path(d) / "pending.json"
        pending.write_text(json.dumps({"1-across": model}), encoding="utf-8")
        changed = step("mend_flag_features", None, pending)
        return changed, json.loads(pending.read_text(encoding="utf-8"))["1-across"]


ch, a = mend({"wordplayOnly": True, "wp": WP, "notes": {}})
check("wordplayOnly with no explanation: empty features", ch == ["1-across"] and a["features"] == {})
ch, a = mend({"definedByPreamble": True, "wp": WP})
check("definedByPreamble the same", ch == ["1-across"] and a["features"] == {})
ch, a = mend({"wordplayOnly": True, "wp": WP, "surface": "s"})
check("a clue with a surface is left", ch == [] and "features" not in a)
ch, a = mend({"wordplayOnly": True, "wp": WP, "aptDefinition": True})
check("a clue with a flat feature key is left", ch == [] and "features" not in a)
ch, a = mend({"def": "Charles", "wp": WP})
check("a plain clue is left: the run owes its explanation", ch == [] and "features" not in a)

for date, want in (("1945-05-01", ["wordplayOnly"]), ("1975-05-01", [])):
    with tempfile.TemporaryDirectory() as d:
        puzzle = Path(d) / "times-1.json"
        puzzle.write_text(json.dumps({"id": "times-1", "date": date, "entries": [
            {"number": 1, "direction": "across", "clue": {"text": "Charles X", "enumeration": "7"},
             "solution": "CHASTEN"}]}), encoding="utf-8")
        C.write_view(puzzle)
        view = json.loads(C.view_path(puzzle).read_text(encoding="utf-8"))
        check(f"view of a Times {date[:4]} puzzle lists flagsAllowed {want}", view.get("flagsAllowed", []) == want)
        # Every flag is in one list or the other: a refused one is said, with its ways out, not just left out.
        refused = view.get("flagsRefused", {})
        check(f"and refuses the rest of CLUE_FLAGS ({date[:4]}), saying what to write instead",
              sorted([*want, *refused]) == sorted(style_profile.CLUE_FLAGS)
              and all("`def`" in w and "andLit" in w and "withheld" in w for w in refused.values()))

with tempfile.TemporaryDirectory() as d:
    puzzle = Path(d) / "times-1.json"
    puzzle.write_text(json.dumps({"id": "times-1", "date": "1961-05-01", "entries": [
        {"number": 1, "direction": "across", "clue": {"text": "Charles X", "enumeration": "7"}, "solution": "CHASTEN"},
        {"number": 2, "direction": "down", "clue": {"text": "Attunes (anag.)", "enumeration": "7"}, "solution": "TETANUS"}]}),
        encoding="utf-8")
    C.write_view(puzzle)
    view = json.loads(C.view_path(puzzle).read_text(encoding="utf-8"))
    check("a labelled band's view names the clues that may take the flag, and refuses it for the rest",
          view.get("wordplayOnlyClues") == ["2-down"] and "flagsAllowed" not in view and "wordplayOnly" in view["flagsRefused"])

check("a JSON fill is read as before", A.read_fill('{"1-across": {"answer": "A", "definition": "b"}}')
      == {"1-across": {"answer": "A", "definition": "b"}})
got = A.read_fill("1-across|POPULAR FRONT|Left-wing alliance\n\n2-down|ONE|A | B\n")
check("pipe lines are read, a definition may hold a pipe", got == {
    "1-across": {"answer": "POPULAR FRONT", "definition": "Left-wing alliance"},
    "2-down": {"answer": "ONE", "definition": "A | B"}})
try:
    A.read_fill("1-across|ONLY TWO")
    check("a short line is refused", False)
except SystemExit:
    check("a short line is refused", True)
check("style_profile.CLUE_FLAGS still names wordplayOnly", "wordplayOnly" in style_profile.CLUE_FLAGS)

raise SystemExit(1 if fails else 0)
