#!/usr/bin/env python3
# A preamble that swaps wordplay between clues: an entry's `wordplaySource` names the entry
# whose printed clue holds its wordplay. The wordplay is translated, viewed and validated
# against that clue, its definition against the entry's own, and the sources must be a
# permutation (puzzle_integrity.check_wordplay_sources).
import _path  # puts tools/ on sys.path
import copy
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import annotation
import apply_annotations as A
import puzzle_integrity as PI
import puzzle_schema
import validate_annotations as v
import wordplay
from _check import want_got_args as check, fails


def entry(n, text, solution):
    return {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": len(solution),
            "clue": {"text": text, "enumeration": str(len(solution))}, "solution": solution}


# CAT's definition is in clue 1; its wordplay is printed in clue 2, beside HOUND's... DOG's definition.
E1 = entry(1, "Pet; D plus OG", "CAT")
E2 = entry(2, "Hound; C and AT", "DOG")
PUZZLE = {"id": "t-1", "preamble": "Each clue holds the wordplay of the other.",
          "wordplaySwap": {"within": "length"}, "entries": [E1, E2]}


def written(puzzle):
    """Both clues annotated as a run writes them, applied as apply does (wordplaySource moved)."""
    p = copy.deepcopy(puzzle)
    runs = {"1-across": {"def": "Pet", "wp": "[C] + [AT]", "wordplaySource": "2-across"},
            "2-across": {"def": "Hound", "wp": "[D] + [OG]", "wordplaySource": "1-across"}}
    for e in p["entries"]:
        eid = annotation.entry_id(e)
        e["annotation"] = A.normalize(runs[eid], e, p["entries"])
        A.move_alteration(e)
    return p


p = written(PUZZLE)
e1, e2 = p["entries"]
check("the source moves onto the entry", ["2-across", "1-across"], [e1.get("wordplaySource"), e2.get("wordplaySource")])
check("the annotation no longer holds it", [False, False], ["wordplaySource" in e1["annotation"], "wordplaySource" in e2["annotation"]])
leaf = e1["annotation"]["wordplay"]["parts"][0]
check("a leaf's `at` is the source clue's", E2["clue"]["text"].index("C"), leaf["at"])
check("the definition's `at` is the entry's own clue", 0, e1["annotation"]["definitions"][0]["at"])

view = annotation.view(e1["annotation"], e1, p)
check("link words come from the source clue, minus its own definition", ["and"], view.get("linkWords"))
check("the source clue is the wordplay's", E2["clue"]["text"], annotation.wordplay_clue(e1, p)[0])

# a quote of the entry's own clue is not in the source clue
bad = copy.deepcopy(PUZZLE)
try:
    A.normalize({"def": "Pet", "wp": "[D] + [OG]", "wordplaySource": "2-across"}, bad["entries"][0], bad["entries"])
    got = "accepted"
except wordplay.WordplayError:
    got = "refused"
check("words of the entry's own clue are not the source's", "refused", got)
try:
    A.normalize({"def": "Pet", "wp": "[C] + [AT]", "wordplaySource": "9-across"}, bad["entries"][0], bad["entries"])
    got = "accepted"
except wordplay.WordplayError:
    got = "refused"
check("a source that is no entry is refused", "refused", got)

# the validator reads each half against its own clue
errs = [m for m in v.validate_puzzle(puzzle_schema.order(copy.deepcopy(p)))[1]
        if "not found in clue" in m or "wordplay:" in m or "wordplaySource" in m]
check("no clue-quote, wordplay or schema error", [], errs)


def flags(puzzle):
    out = []
    PI.check_wordplay_sources(puzzle, out)
    return [f[2] for f in out]


check("a permutation within the declared group passes", [], flags(p))
q = copy.deepcopy(p)
q["entries"][1]["wordplaySource"] = "2-across"
check("an entry's own clue is not a source", 1, len([f for f in flags(q) if "the entry itself" in f]))
q = copy.deepcopy(p)
q["entries"].append(entry(3, "Third; X", "OWL"))
q["entries"][2]["wordplaySource"] = "2-across"
check("two entries sharing a source are refused", 1, len([f for f in flags(q) if "also" in f]))
q = copy.deepcopy(p)
q["entries"][0]["wordplaySource"] = "7-across"
check("a source that is no entry is flagged", 1, len([f for f in flags(q) if "no entry" in f]))
q = copy.deepcopy(p)
q["wordplaySwap"] = {"within": "initial"}
check("sources outside the same-initial group are flagged", 2, len([f for f in flags(q) if "same initial" in f]))
q = copy.deepcopy(p)
q["entries"].append(entry(3, "Third; X", "OWLS"))
q["entries"][0]["wordplaySource"] = "3-across"
check("sources outside the same-length group are flagged", 1, len([f for f in flags(q) if "same length" in f]))
q = copy.deepcopy(p)
del q["entries"][1]["wordplaySource"]
check("a swap that is not a permutation is flagged", 1, len([f for f in flags(q) if "permute" in f]))
q = copy.deepcopy(p)
del q["preamble"]
check("a source with no preamble is flagged", 1, len([f for f in flags(q) if "preamble" in f]))
q["preambleReport"] = {"from": "blog", "text": PUZZLE["preamble"], "url": "https://x.test"}
check("a reported preamble stands where the printed one does", [], [f for f in flags(q) if "preamble" in f])
check("a plain puzzle is clean", [], flags({"id": "t-2", "entries": [E1, E2]}))
check("the schema takes the field and the puzzle key", [], [m for m in puzzle_schema.validate(puzzle_schema.order(copy.deepcopy(p))) if not m.startswith(("$: missing required key", "$: matches none"))])

# Azed 2064 12-across: where each clue holds a one-word definition of its own light but belongs as a whole to another, that
# word is no stray word of the wordplay taken from there.
WHOLE = ("Each clue includes a one-word definition of the answer required at the number where it stands but belongs as a whole "
         "to a word of the same length elsewhere.")


def loose(source_text, preamble=WHOLE):
    """The words the coverage check finds loose in 1-across, whose wordplay is printed in clue 2, `source_text`."""
    p = copy.deepcopy(PUZZLE)
    p["preamble"] = preamble
    p["entries"][1]["clue"]["text"] = source_text
    return [m.split("clue word(s) ")[1].split(" belong")[0] for m in v.validate_puzzle(puzzle_schema.order(written(p)))[2]
            if m.startswith("1A:") and "belong to neither" in m]


check("the source clue's own definition is no loose word", [], loose("Hound; C and AT"))
check("nor where the preamble only swaps the wordplay", [], loose("Hound; C and AT", PUZZLE["preamble"]))

if fails:
    raise SystemExit(len(fails))
print("all wordplaySource checks passed")
