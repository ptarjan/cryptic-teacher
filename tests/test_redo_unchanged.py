#!/usr/bin/env python3
# A re-annotation scoped to some clues (annotateOnly) writes just those, and a
# redo that is the same tree and letters in other words leaves the old hint as
# it was (10-16..18: ~17% of reruns rewrote clues that were not due, ~6% redid
# one into the same tree).
#
#     python3 tests/test_redo_unchanged.py
import copy
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import apply_annotations as A
import annotation
import fetch_puzzle as F
import groups
import shape_queue as Q

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

# bones(): prose is not the tree.
old = {"definitions": [{"text": "d"}],
       "wordplay": {"op": "charade", "parts": [{"words": "x", "gives": "X", "at": 3, "note": "one"}]},
       "explanation": {"walkthrough": "w"}, "features": {"aptDefinition": False}}
reworded = copy.deepcopy(old)
reworded["wordplay"]["parts"][0]["note"] = "other words"
reworded["explanation"]["walkthrough"] = "new prose"
check("same tree, new prose: adds nothing", A.redo_adds_nothing(old, reworded))
check("identical: adds nothing", A.redo_adds_nothing(old, copy.deepcopy(old)))
for what, edit in [("letters", lambda a: a["wordplay"]["parts"][0].update(gives="Y")),
                   ("op", lambda a: a["wordplay"].update(op="anagram")),
                   ("position", lambda a: a["wordplay"]["parts"][0].update(at=4)),
                   ("unchecked flag", lambda a: a["wordplay"]["parts"][0].update(unchecked=True)),
                   ("definition", lambda a: a["definitions"][0].update(text="e"))]:
    changed = copy.deepcopy(reworded)
    edit(changed)
    check(f"a changed {what} is a real redo", not A.redo_adds_nothing(old, changed))
check("a clue listed for its walkthrough is redone for the prose",
      not A.redo_adds_nothing(old, reworded, "walkthrough: step unnamed"))
for why in (Q.LINK_JOINED, "answer_key_mend: key SLOTHING misread, now CLOTHING"):
    check(f"a clue whose answer changed under its hint is redone for the prose ({why[:15]})",
          not A.redo_adds_nothing(old, reworded, why))
check("no old hint: nothing to keep", not A.redo_adds_nothing(None, reworded))

# apply(): a key outside annotateOnly never rewrites its clue.
tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp
Q.PATH = tmp / "shape_reannotate.json"
Q.PATH.write_text("[]")
for src in F.puzzle_files():
    puzzle = F.read_puzzle_file(src)
    cont = groups.leader_of(puzzle["entries"])
    clues = [e for e in puzzle["entries"] if groups.entry_id(e) not in cont]
    if len(clues) >= 6 and all(e.get("annotation") for e in clues):
        break
path = tmp / src.name
annotation.drop_retired_flags(puzzle)     # the corpus copy may still carry the retired flag a write drops
path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
a, b = clues[0], clues[1]
aid, bid = groups.entry_id(a), groups.entry_id(b)
before = F.read_puzzle_file(path)
want_b = json.dumps(next(e for e in before["entries"] if groups.entry_id(e) == bid), sort_keys=True)

# The run sends b back as it is, but landing it would rewrite it (stand-in for
# the "at" and prose a normalisation derives).
landed = A.landed
def rewriting(ann, entry, entries, eid, *rest, **kw):
    # Forwards whatever apply() passes, so a new landed() argument cannot break it.
    got = copy.deepcopy(landed(ann, entry, entries, eid, *rest, **kw))
    if got is not None and eid == bid:
        got["explanation"] = {"walkthrough": "rewritten on landing"}
    return got
A.landed = rewriting
A.apply(path, {aid: a["annotation"], bid: copy.deepcopy(b["annotation"])}, by="human", only=[aid])
A.landed = landed
after = F.read_puzzle_file(path)
check("a clue outside annotateOnly stays byte for byte",
      json.dumps(next(e for e in after["entries"] if groups.entry_id(e) == bid), sort_keys=True) == want_b)

# A redo of the prose survives the next `check`: that applies the file again, after the first
# apply pruned the clue's row, so HEAD's row says what the redo was for (independent-4289 24d).
annotation.drop_retired_flags(puzzle)     # the corpus copy may still carry the retired flag a write drops
path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
head = {groups.entry_id(e): copy.deepcopy(e) for e in before["entries"]}
saved = A.committed_entries, Q.head_rows, Q.findings, Q.regressions, A.landed
A.committed_entries = lambda p: copy.deepcopy(head)
Q.head_rows = lambda pid: {f"{pid}#{Q.clue_key(a)}": {"id": f"{pid}#{Q.clue_key(a)}", "reason": "metaDraft: told"}}
Q.findings = lambda e, ann=None, pid=None: []
Q.regressions = lambda e, n: []
A.landed = lambda ann, *rest, **kw: copy.deepcopy(ann)
redone = copy.deepcopy(a["annotation"])
redone["explanation"] = {**(redone.get("explanation") or {}), "walkthrough": "Told anew."}
def on_file():
    return next(e for e in F.read_puzzle_file(path)["entries"] if groups.entry_id(e) == aid)["annotation"]
for n in (1, 2):
    A.apply(path, {aid: copy.deepcopy(redone)}, by="human", only=[aid])
    check(f"a prose redo stands after apply {n}", (on_file().get("explanation") or {}).get("walkthrough") == "Told anew.")
A.apply(path, {aid: None}, by="human", only=[aid])
check("a null after it puts the committed hint back", on_file() == head[aid]["annotation"])
A.committed_entries, Q.head_rows, Q.findings, Q.regressions, A.landed = saved

# A listed clue a run withheld for the text it still has is not due again.
import annotate_check
flagged, Q.flagged = Q.flagged, lambda p: {"1-across": "linkVocab: x"}
held = {"id": "x-1", "entries": [{"number": 1, "direction": "across", "clue": {"text": "Dig ground"},
                                  F.WITHHELD: {"why": "w", "clue": "Dig ground"}}]}
check("a withheld clue is not bought again", annotate_check.shape_due(held) == [])
held["entries"][0]["clue"]["text"] = "Dig the ground"
check("until its text changes", annotate_check.shape_due(held) == ["1-across"])
Q.flagged = flagged

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
