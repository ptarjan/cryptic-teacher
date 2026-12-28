#!/usr/bin/env python3
# A linked leg that points at the group and then adds a definition of its own may print its own light's count.
#
#     python3 tests/test_opening_pointer.py
#
# canberra-841229's 5-down "See 1 (Alias Maria) (3,4)" and canberra-880321's 22-down "(See 14) (Applause from Palmer?) (4)"
# are legs of a longer answer whose head carries the full count. A wrong count, a pointer at a light outside the group and
# wordplay that only mentions a light are still refused.
import _path  # puts tools/ on sys.path

import groups
import puzzle_integrity
from _check import got_want_below_repr as check, fails


def entry(n, d, solution, text, enum, **more):
    return {"number": n, "direction": d, "position": {"x": 0, "y": n}, "length": len(solution),
            "clue": {"text": text, "enumeration": enum}, "solution": solution, **more}


def flags(text, enum="3,4", head="6,3,4,3,2,4,5"):
    p = {"id": "cryptic-99996", "entries": [
        entry(1, "down", "TAKING", "Gaining an unfair advantage", head, group=["1-down", "5-down", "4-down"]),
        entry(4, "down", "OUTOFONESSAILS", "See 1", None),
        entry(5, "down", "THEWIND", text, enum)]}
    out = []
    puzzle_integrity.check_length(p, p["entries"], out)
    return [f[0] for f in out]


check("841229's leg", flags("See 1 (Alias Maria)"), [])
check("880321's bracketed pointer", flags("(See 1) (Alias Maria)"), [])
check("a wrong count is refused", flags("See 1 (Alias Maria)", "3,5"), ["LENGTH"])
check("a pointer outside the group is refused", flags("See 9 (Alias Maria)"), ["LENGTH"])
check("a pointer at itself is refused", flags("See 5 (Alias Maria)"), ["LENGTH"])
check("wordplay that mentions a light is refused", flags("See 1 if confused about Maria"), ["LENGTH"])
check("a leg with an ordinary clue is refused", flags("Alias Maria"), ["LENGTH"])
check("the head is still measured", flags("See 1 (Alias Maria)", head="6,3,4"), ["LENGTH"])

check("bracketed pointer", groups.opening_pointer("(See 14) (Lion, strong and willingly ancient!)"), [14])
check("two lights named", groups.opening_pointer("See 14 and 21 (Applause)"), [14, 21])
check("a bare pointer is is_pointer's", groups.opening_pointer("(See 14)"), [])

print(f"opening_pointer: {'all checks passed' if not fails else f'{len(fails)} FAILED'}")
raise SystemExit(1 if fails else 0)
