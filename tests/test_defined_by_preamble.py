#!/usr/bin/env python3
# definedByPreamble stands in for `definitions` only where the puzzle prints a
# preamble, and never beside a definition.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import puzzle_schema
import validate_annotations as v

def errors(ann, preamble=None):
    base = {"type": ["charade"], "answer": "TURNSTONE", "explanation": {"walkthrough": "w"},
            "assembly": {"pieces": ["TURNS", "TONE"]},
            "blocks": [{"clueFragment": "Changes", "gives": "TURNS"},
                       {"clueFragment": "colour", "gives": "TONE"}]}
    puzzle = {"id": "azed-1", "entries": [{"number": 1, "direction": "across",
              "clue": {"text": "Changes colour", "enumeration": "9"}, "solution": "TURNSTONE",
              "annotation": {**base, **ann}}]}
    if preamble:
        puzzle["preamble"] = preamble
    return [e for e in v.validate_puzzle(puzzle_schema.order(puzzle))[1]
            if "missing annotation field 'blocks'" not in e
            and ("definition" in e or "Preamble" in e or "preamble" in e)]

fails = 0
def check(name, want_error, got):
    global fails
    ok = bool(got) == want_error
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else got)

check("flag with a preamble replaces the definition", False,
      errors({"definedByPreamble": True}, "Unclued answers are birds."))
check("flag without a preamble", True, errors({"definedByPreamble": True}))
check("flag beside a definition", True,
      errors({"definedByPreamble": True, "definitions": [{"text": "colour", "at": 8}]}, "Birds."))
check("flag false is not a spelling of absent", True,
      errors({"definedByPreamble": False, "definitions": [{"text": "colour", "at": 8}]}, "Birds."))
check("no flag, no definition", True, errors({}, "Birds."))

# The first check mends a flag that sits beside a definition in a puzzle with no preamble
# (annotate audit 10-30), and leaves every other shape to the validator.
import apply_annotations as A
defd = {"definedByPreamble": True, "definitions": [{"text": "colour", "at": 8}], "x": 1}
bare = {"definedByPreamble": True, "x": 1}
mended = A.drop_spare_preamble_flag(defd, {"entries": []})
check("spare flag beside a definition is dropped", False,
      [] if "definedByPreamble" not in mended and mended["definitions"] == defd["definitions"] else ["kept"])
check("flag with no definition stays (the preamble we lack)", False,
      [] if A.drop_spare_preamble_flag(bare, {"entries": []}) == bare else ["changed"])
check("a puzzle with a preamble is the validator's", False,
      [] if A.drop_spare_preamble_flag(defd, {"entries": [], "preamble": "Birds."}) == defd else ["changed"])
check("no puzzle given, nothing mended", False,
      [] if A.drop_spare_preamble_flag(defd, None) == defd else ["changed"])
# the refusal says what to write
msg = [e for e in v.validate_puzzle(puzzle_schema.order({"id": "azed-1", "entries": [{"number": 1,
       "direction": "across", "clue": {"text": "Changes colour", "enumeration": "9"},
       "solution": "TURNSTONE", "annotation": {"definedByPreamble": True}}]}))[1]
       if "has no preamble" in e]
check("refusal keeps the alert's prefix and names the way out", False,
      [] if msg and "as `def` and drop the flag" in msg[0] else msg)
import discard_alert
check("discard_alert still reads it as the silent kind", False,
      [] if discard_alert.silent({}, msg) else msg)
# Step 3a (docs 4.4): only Genius, Listener, Azed and Mephisto puzzles that print a preamble may use it.
import shape_queue


def refused(pid, preamble=None, queued=False):
    puzzle = {"id": pid, "entries": [{"number": 1, "direction": "across",
              "clue": {"text": "Changes colour", "enumeration": "9"}, "solution": "TURNSTONE",
              "annotation": {"type": ["charade"], "answer": "TURNSTONE", "definedByPreamble": True,
                             "blocks": [{"clueFragment": "Changes", "gives": "TURNS"},
                                        {"clueFragment": "colour", "gives": "TONE"}]}}]}
    if pid.startswith("authored"):
        puzzle["series"] = "authored"  # is_authored reads the field, never the id
    if preamble:
        puzzle["preamble"] = preamble
    real = shape_queue.rows
    shape_queue.rows = lambda: [{"id": f"{pid}#1a", "reason": "definedByPreamble outside preamble device"}] if queued else []
    try:
        errs, warns = v.validate_puzzle(puzzle_schema.order(puzzle))[1:3]
    finally:
        shape_queue.rows = real
    return ([m for m in errs if "definedByPreamble is not allowed" in m],
            [m for m in warns if "definedByPreamble is not allowed" in m])


for s in ("genius", "listener", "azed", "mephisto"):
    check(f"{s} with a preamble may use it", False, refused(f"{s}-1", "Birds.")[0])
    check(f"{s} with no preamble is refused (and says so)", True, refused(f"{s}-1")[0])
for s in ("times", "cryptic", "telegraph", "ftcryptic", "independent", "nation", "authored"):
    want = s != "authored"
    check(f"{s} with a preamble is {'refused' if want else 'left to its own preamble check'}", want, refused(f"{s}-1", "Birds.")[0])
e, w = refused("times-1", "Birds.", queued=True)
check("a queued clue is a warning, not an error", False, e)
check("a queued clue warns", True, w)

if fails:
    raise SystemExit(fails)
print("all definedByPreamble checks passed")
