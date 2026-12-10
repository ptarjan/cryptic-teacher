#!/usr/bin/env python3
# find_renarration.without_assembly and annotate_check.mend_assembly_walkthroughs: a clause that
# only places pieces ("'about' puts AN round GNOME") is dropped from a model-shape walkthrough;
# a clause that says anything else stays.
#
#     python3 tests/test_mend_assembly_walkthroughs.py
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import annotate_check as C
from find_renarration import without_assembly as W

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


check("pure assembly becomes none", W("'about' puts AN round GNOME.") == "none")
check("two clauses, both pure", W("'back' turns GET into TEG, and 'in' puts that inside CORE.") == "none")
check("a false path stays, the assembly goes",
      W("'Mark' is a blemish, not a person. 'accepting' puts HOL inside SCAR.")
      == "'Mark' is a blemish, not a person.")
check("semicolon clause dropped, capital restored",
      W("'inside' puts ILL within POW; it is not slang for being in jail.")
      == "It is not slang for being in jail.")
check("a gloss in the clause keeps it",
      W("'in' puts LAB (the Labour party) and I inside WALES.") is None)
check("a split instruction keeps its clause", W("Split 'indeed' into 'in deed': 'in' puts PART inside DEED.") is None)
check("one named piece is not assembly", W("'in' puts the grapes inside ROOF.") is None)
check("teaching language keeps the clause", W("ER is the standard abbreviation: 'in' puts ER inside RAT.") is None)
check("no assembly, no change", W("The hyphen is really a dash.") is None)

with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "pending.json"
    model = {"def": "Shop", "wp": "[pop]POP", "surface": "s"}
    p.write_text(json.dumps({"1-across": dict(model, walkthrough="'in' puts OD inside RHA."),
                             "2-across": dict(model, walkthrough="A tip.")}), encoding="utf-8")
    changed = C.mend_assembly_walkthroughs(None, p)
    got = json.loads(p.read_text(encoding="utf-8"))
    check("only the clue with assembly changes", changed == ["1-across"])
    check("and says none", got["1-across"]["walkthrough"] == "none" and got["2-across"]["walkthrough"] == "A tip.")

raise SystemExit(1 if fails else 0)
