#!/usr/bin/env python3
# A field an annotator may never change (validate_committed.HAND_FILED) is put back as filed, not a reason to discard
# a finished puzzle (canberra-931011, "preambleReport changed"); a changed clue or answer is still refused.
#
#     python3 tests/test_put_back_filed.py
import copy
import json
import sys
import tempfile
from pathlib import Path

import _path  # noqa: F401  puts tools/ on sys.path
import preamble_rows
import put_back_filed
import validate_committed as VC
from _check import detailed as check
from _check import fails

REPORT = {"from": "answers", "text": "Every across answer is entered without its first three letters."}
GRANT = [{"grants": ["noDefinition"], "words": "some clues lack a definition"}]
HEAD = {"id": "t-1", "preambleReport": REPORT, "preambleGrants": GRANT, "entries": [
    {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"text": "Feline"},
     "solution": "CAT", "annotation": {}}]}
path = Path(tempfile.mkdtemp()) / "t-1.json"
real = VC.committed_top, preamble_rows.held


def refusals(puzzle):
    errors = []
    VC.check_hand_filed_unchanged(puzzle, path, errors)
    return errors


def mended(head, run):
    VC.committed_top = lambda p: copy.deepcopy(head)
    path.write_text(json.dumps(run))
    put = put_back_filed.put_back(path)
    return put, json.loads(path.read_text())


preamble_rows.held = dict
for field, wrong in (("preambleReport", {"from": "answers", "text": "Another."}), ("preambleGrants", []),
                     ("themeClue", "1-across"), ("fullSquares", [{"x": 0, "y": 0, "letters": "AB"}])):
    for run in ({**HEAD, field: wrong}, {k: v for k, v in HEAD.items() if k != field}):
        if run.get(field) == HEAD.get(field):
            continue
        VC.committed_top = lambda p: copy.deepcopy(HEAD)
        check(f"a changed {field} is refused", any(f"{field} changed" in e for e in refusals(run)), refusals(run))
        put, now = mended(HEAD, run)
        check(f"and put back ({field})", put == [field] and now.get(field) == HEAD.get(field), (put, now.get(field)))
        check(f"then passes ({field})", not refusals(now), refusals(now))

# Filed in preambles.json after HEAD's file: the write puts the row on, which is no change; another value is put back.
bare = {k: v for k, v in HEAD.items() if k not in ("preambleReport", "preambleGrants")}
preamble_rows.held = lambda: {"t-1": {"preambleReport": REPORT, "preambleGrants": []}}
VC.committed_top = lambda p: copy.deepcopy(bare)
added = {**bare, "preambleReport": REPORT}
check("the filed row's note is not a change", not refusals(added), refusals(added))
put, now = mended(bare, {**bare, "preambleReport": {"from": "answers", "text": "Another."}})
check("another note goes back to the filed one", put == ["preambleReport"] and now["preambleReport"] == REPORT, now)

# Clues and answers are not the mender's: they stay as the run left them, for the validator to refuse.
reworded = copy.deepcopy(HEAD)
reworded["entries"][0]["clue"]["text"] = "Small feline"
put, now = mended(HEAD, reworded)
check("a changed clue is left", put == [] and now["entries"][0]["clue"]["text"] == "Small feline", now)
errors = []
VC.check_clue_unchanged(now, path, errors)
check("and still refused", any("clue changed" in e for e in errors), errors)

VC.committed_top, preamble_rows.held = real
sys.exit(1 if fails else 0)
