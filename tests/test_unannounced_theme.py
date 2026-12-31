#!/usr/bin/env python3
# A theme the paper announced nowhere (canberra-890220: every Across answer is a poet, no clue defines it): the
# puzzle's row of preambles.json is a `preambleReport` worked out from the answers, never a `preamble`, and its grant
# lets those clues, on that puzzle alone, have no definition.
import _path  # puts tools/ on sys.path

import apply_solution
import preamble_grants
import preamble_rows
from _check import detailed_got as check, fails

ROW = preamble_rows.held()["canberra-890220"]
ENTRIES = [{"number": 1, "direction": direction, "length": 4, "position": {"x": 0, "y": 0},
            "clue": {"text": "Eggs on", "enumeration": "4"}} for direction in ("across", "down")]
BARE = {"id": "canberra-890220", "entries": ENTRIES}
themed, _ = preamble_rows.apply(BARE, ROW)

check("the words are ours, not the paper's", "preamble" not in themed and themed["preambleReport"]["from"] == "answers",
      themed)
check("they say the paper printed none", "printed no introduction" in preamble_grants.stated(themed), ROW)
check("the grant quotes them", preamble_grants.problems(themed) == [], preamble_grants.problems(themed))


def refused(puzzle):
    return apply_solution.check_definitions(puzzle, {"1-across": "", "1-down": ""})


got = refused(themed)
check("a blank definition stands Across and nowhere else", len(got) == 1 and got[0].startswith("1-down"), got)
got = refused(BARE)
check("without the row both are refused", len(got) == 2, got)

raise SystemExit(1 if fails else 0)
