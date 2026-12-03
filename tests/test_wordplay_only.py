#!/usr/bin/env python3
# wordplayOnly: a clue with no defining word (old Times "Charles X" = CHAS + TEN). Accepted only
# with no definition and every clue word a leaf or indicator of the wordplay.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import annotation
import puzzle_schema
import validate_annotations as v

def run(clue, solution, model):
    entry = {"number": 9, "direction": "across", "clue": {"text": clue, "enumeration": str(len(solution))},
             "solution": solution}
    puzzle = {"id": "t-1", "entries": [entry]}
    entry["annotation"] = annotation.from_model(model, entry, puzzle)
    return [e for e in v.validate_puzzle(puzzle_schema.order(puzzle))[1]
            if "wordplayOnly" in e or "definition" in e or "missing annotation field" in e]

fails = 0
def check(name, want_error, got):
    global fails
    ok = bool(got) == want_error
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else got)

WP = "[Charles]CHAS + [X]TEN"
check("Charles X is wordplay only", False, run("Charles X", "CHASTEN", {"wp": WP, "wordplayOnly": True}))
check("no flag, no def is refused", True, run("Charles X", "CHASTEN", {"wp": WP}))
check("flag beside a def is refused", True,
      run("Charles X", "CHASTEN", {"def": "Charles", "wp": WP, "wordplayOnly": True}))
got = run("Charles X now", "CHASTEN", {"wp": WP, "wordplayOnly": True})
check("flag with an unused clue word is refused", True, got)
check("refusal names the word", False, [] if any("now" in e for e in got) else got)
check("a joiner word left over is accepted", False,
      run("Charles and X", "CHASTEN", {"wp": WP, "wordplayOnly": True}))
check("quote marks round a fragment are accepted", False,
      run("'Charles' X", "CHASTEN", {"wp": WP, "wordplayOnly": True}))
check("a content word left over is still refused", True,
      run("Charles and now X", "CHASTEN", {"wp": WP, "wordplayOnly": True}))
if fails:
    sys.exit(1)
print("all wordplayOnly checks passed")
