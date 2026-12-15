#!/usr/bin/env python3
# A pointer that names the head is the head's tail, not a light of its own chosen by length.
#
#     python3 tests/test_prefer_pointers.py
#
# cryptic-20892's 18-down "(6,8)" CHALET BUNGALOW was grouped with 1-down WOOLPACK "(8)", a clue of its own as long as the
# pointer's light, while 15-down "See 18" (BUNGALOW) stood in no group (POINTER_UNHELD). repair_fetched.prefer_pointers puts the
# pointer in the group and leaves 1-down its own answer.
import _path  # puts tools/ on sys.path
import copy

import puzzle_integrity
import repair_fetched

fails = 0


def check(name, got, want):
    global fails
    if got == want:
        print(f"  ok: {name}")
    else:
        fails += 1
        print(f"  FAIL: {name}\n    want {want!r}\n    got  {got!r}")


def entry(n, d, solution, text, enum=None, **more):
    clue = {"text": text, **({"enumeration": enum} if enum else {})}
    return {"number": n, "direction": d, "position": {"x": 0, "y": n}, "length": len(solution), "clue": clue,
            "solution": solution, **more}


puzzle = {"id": "cryptic-99997", "number": 99997, "series": "cryptic", "name": "Cryptic 99,997", "date": "1997-02-20",
          "dimensions": {"cols": 15, "rows": 15},
          "source": {"url": "https://example.com/c99997", "gridOrigin": "published",
                     "acquiredBy": "tools/file_archive_org_puzzles.py"},
          "entries": [entry(1, "down", "WOOLPACK", "Cards for carding?", "8"),
                      entry(15, "down", "BUNGALOW", "See 18"),
                      entry(18, "down", "CHALET", "One allowed a little patisserie girl to be eaten by a dog", "6,8",
                            group=["18-down", "1-down"])]}


def flags(p):
    out = []
    puzzle_integrity.check_unheld_pointers(p, out)
    puzzle_integrity.check_length(p, p["entries"], out)
    return [f[0] for f in out]


check("refused before", sorted(flags(puzzle)), ["LENGTH", "POINTER_UNHELD"])
p = copy.deepcopy(puzzle)
check("the swap is named", repair_fetched.prefer_pointers(p), [("18-down", "15-down", "1-down")])
check("the group has the pointer", p["entries"][2]["group"], ["18-down", "15-down"])
check("the gate has nothing to say", flags(p), [])
check("done once", repair_fetched.prefer_pointers(p), [])
both = copy.deepcopy(puzzle)
both["entries"][1]["length"] = 7
both["entries"][1]["solution"] = "BUNGALO"
check("a pointer whose cells the count does not cut into is not taken", repair_fetched.prefer_pointers(both), [])
fixed, notes = repair_fetched.mechanical(copy.deepcopy(puzzle), repair_fetched.ARCHIVE_FILER)
check("mechanical makes it for an archive reading", fixed["entries"][2]["group"], ["18-down", "15-down"])
check("and does not name 1-down selfClued", fixed["entries"][2].get("selfClued"), None)

print(f"prefer_pointers: {'all checks passed' if not fails else f'{fails} FAILED'}")
raise SystemExit(1 if fails else 0)
