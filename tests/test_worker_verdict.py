#!/usr/bin/env python3
# The table of tools/worker_verdict.py: every verdict from its facts, the order of the rows, and what a fact left out
# means. tests/test_worker_verdict.sh runs the shell that gathers the facts.
#
#     python3 tests/test_worker_verdict.py
import subprocess
import sys
from pathlib import Path

from _check import fails
from _check import plain as check

TOOL = Path(__file__).resolve().parent.parent / "tools" / "worker_verdict.py"
sys.path.insert(0, str(TOOL.parent))
import worker_verdict as V

BAD = "times-1: 3/4 annotated — FAIL\n  ERROR: 5D: block gives II"
BLANK = "times-1: 3/4 annotated — FAIL\n  ERROR: 5D,7A: no annotation. Every clue"
BOTH = BLANK + "\n  ERROR: 9A: block gives II"
NONE = "times-1: 0/4 annotated — FAIL\n  ERROR: 5D: no annotation."
FIRST = {"what": "Annotate", "first": "failed", "log": BAD}
FIXED = {**FIRST, "fixed": "1", "fix_rc": "0"}
SECOND = {**FIXED, "second": "failed", "log2": BAD}
CUT = {**SECOND, "fix_rc": "1", "keep_cutoff": "1", "session": "1"}
OK = {"what": "Annotate", "first": "ok"}

#: the case, its facts, the verdict, words its message has.
CASES = [
    ("a run that took its work back", {**OK, "withdrawn": "9A beat me"}, "withdraw", "9A beat me"),
    ("its fix run did", {**FIXED, "withdrawn": "no"}, "withdraw", "withdrew"),
    ("the disk refused a file and nothing changed", {"untouched": "1", "disk_refused": "1"}, "put-back", "media disk"),
    ("the disk is away and nothing changed", {"untouched": "1", "disk_away": "1"}, "put-back", "media disk"),
    ("the disk is away but the run wrote", {**OK, "disk_away": "1"}, "ship", "validated"),
    ("nothing changed and the disk serves", {**OK, "untouched": "1", "unchanged": "1"}, "no-change", "Annotate produced"),

    ("only a preamble is lacking", {**FIRST, "wants": "1D 4D"}, "await-preamble", "1D 4D"),
    ("so too when the bag hit its limit", {**FIRST, "wants": "1D", "turn_limit": "1"}, "await-preamble", "1D"),
    ("mid-edit at the turn limit", {**FIRST, "turn_limit": "1"}, "put-back", "turn limit"),
    ("the validator died", {**FIRST, "log": "Traceback"}, "put-back", "without naming a clue"),
    ("the validator printed nothing", {**FIRST, "log": ""}, "put-back", "without naming a clue"),
    ("a clue fails", FIRST, "fix", "5D: block gives II"),
    ("the fix run mended it", {**FIXED, "second": "ok"}, "ship", "validated"),

    ("a cut-off fix run", CUT, "resume", "exit 1"),
    ("nobody resumes it", {**CUT, "keep_cutoff": ""}, "park", "5D"),
    ("the API refused it", {**CUT, "api_refused": "1"}, "park", "5D"),
    ("its conversation is gone", {**CUT, "session": ""}, "park", "5D"),
    ("the fix run ended by itself", {**CUT, "fix_rc": "0"}, "park", "5D"),
    ("an answer to solve again", {**SECOND, "reopen": "5-down", "reopened": "1"}, "reopen", "5-down"),
    ("which could not be reopened", {**SECOND, "reopen": "5-down", "judge": "alert"}, "park", "5D"),
    ("and then waits for a preamble", {**SECOND, "reopen": "5-down", "wants": "5D"}, "await-preamble", "5D"),
    ("a preamble lacking after the fix run", {**SECOND, "wants": "1D"}, "await-preamble", "1D"),
    ("the first discard", {**SECOND, "judge": "retry"}, "retry", "one more try"),
    ("the second", {**SECOND, "judge": "alert"}, "park", "5D: block gives II"),
    ("a class seen before", {**SECOND, "judge": "ledger"}, "park", "parked"),
    ("one no rerun can mend", {**SECOND, "judge": "silent"}, "park", "parked"),

    ("only blanks failed", {**SECOND, "log2": BLANK, "deploys": "1"}, "ship-partial", "only blank clues"),
    ("blanks the deploy refuses", {**SECOND, "log2": BLANK, "judge": "alert"}, "park", "no annotation"),
    ("a blank beside another error", {**SECOND, "log2": BOTH, "deploys": "1"}, "park", "no annotation"),
    ("no hint at all", {**SECOND, "log2": NONE, "deploys": "1"}, "park", "no annotation"),
    ("blanks of an answer that would not reopen", {**SECOND, "log2": BLANK, "deploys": "1", "reopen": "5-down"}, "park", ""),
    ("the failing clues dropped", {**SECOND, "drops": "5-down", "log3": BLANK, "deploys": "1", "judge": "retry"},
     "ship-partial", "(5-down) dropped"),
    ("dropped, and it still fails", {**SECOND, "drops": "5-down", "log3": BOTH, "judge": "retry"}, "retry", ""),

    ("the second look sends a light back", {**OK, "look": "12-across", "look_reopened": "1"}, "reopen", "12-across"),
    ("which could not be reopened, so it ships", {**OK, "look": "12-across"}, "ship", ""),
    ("only its rows changed", {**OK, "unchanged": "1", "rows": "1"}, "ship-rows", "rows"),
    ("ours stands against the blog", {**OK, "unchanged": "1", "blog_kept": "2"}, "ship-rows", "rows"),
    ("clues dropped back to the file as committed",
     {**SECOND, "drops": "5-down", "log3": BLANK, "deploys": "1", "unchanged": "1"}, "no-change", ""),
    ("a sound run", OK, "ship", "Annotate validated"),
    ("no facts", {}, "unknown", "no row"),
]
for label, facts, verdict, words in CASES:
    got, said = V.decide(facts)
    check(f"{label}: {verdict} (got {got}: {said})", got == verdict and words in said and "\n" not in said)

rows = {next((i for i, (_, holds, _) in enumerate(V.TABLE) if holds(V.Facts(facts))), None) for _, facts, _, _ in CASES}
check("every row of the table answers for some case above", rows == {None, *range(len(V.TABLE))})

told = subprocess.run([sys.executable, str(TOOL)], input=b"first\0failed\0log\0" + BAD.encode() + b"\0",
                      capture_output=True, check=False)
check("as the shell calls it: the verdict on one line, its message on the next",
      told.returncode == 0 and told.stdout.decode().splitlines()[0] == "fix" and len(told.stdout.splitlines()) == 2)
sys.exit(1 if fails else 0)
