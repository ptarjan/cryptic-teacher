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
    puzzle = {"id": "times-1", "date": "1945-05-01", "entries": [entry]}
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
got = run("Charles X now", "CHASTEN", {"wp": WP})
check("a missing def names the uncovered clue words", False,
      [] if any("missing annotation field 'definitions'" in e and "among them: now" in e for e in got) else got)
check("a printed '(two words)' hint is not an uncovered clue word", False,
      run("Charles X (two words)", "CHASTEN", {"wp": WP, "wordplayOnly": True}))
check("a hint that is not a worded count is still an uncovered word", True,
      run("Charles X (now)", "CHASTEN", {"wp": WP, "wordplayOnly": True}))


def warned(clue, solution, model):
    entry = {"number": 9, "direction": "across", "clue": {"text": clue, "enumeration": str(len(solution))},
             "solution": solution}
    puzzle = {"id": "times-1", "date": "1945-05-01", "entries": [entry]}
    entry["annotation"] = annotation.from_model(model, entry, puzzle)
    return [w for w in v.validate_puzzle(puzzle_schema.order(puzzle))[2]
            if "no explanation.definitionFit" in w or "no explanation.surface" in w]


# No defining word: nothing for definitionFit to say; a bare "(anag.)" clue has no scene for surface.
ANAG = {"wp": "ana<anag.>([Toad in tripe])", "wordplayOnly": True,
        "notes": {"anag.": "the old label for an anagram, telling the solver to rearrange the letters before it"}}
got = warned("Toad in tripe (anag.)", "TREPIDATION", ANAG)
check("wordplayOnly needs no definitionFit", False, [w for w in got if "definitionFit" in w])
check("a bare (anag.) clue needs no surface", False, [w for w in got if "surface" in w])
got = warned("Bird with the German offspring", "HENDERSON",
             {"wp": "[Bird]HEN + [the German]DER + [offspring]SON", "wordplayOnly": True})
check("wordplayOnly needs no definitionFit (charade)", False, [w for w in got if "definitionFit" in w])
check("a wordplayOnly clue that paints a scene still wants its surface", True,
      [w for w in got if "surface" in w])
if fails:
    sys.exit(1)
print("all wordplayOnly checks passed")
