#!/usr/bin/env python3
# A null, or a key the run left out, never blanks a hint HEAD has for the same answer and clue,
# however many times the run is checked and whatever a write has normalised since: genius-211
# (12-10), a _ann file of 6 clues and 25 nulls, kept the 25 hints on the first check and blanked
# them on a later one, because the first apply had dropped a retired flag from the hints it kept
# and they no longer equalled HEAD's own copy. Only an explicit `{"withheld": why}` blanks one.
# apply and annotate_check's preview share the one rule (apply_annotations.keep_on_null).
#
#     python3 tests/test_null_keeps_committed.py
import copy
import json
import os
import sys
import tempfile
from pathlib import Path

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import annotate_check as AC
import annotation
import apply_annotations as A
import fetch_puzzle as F
import groups
import shape_queue as Q
from groups import entry_id

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp
Q.PATH = tmp / "shape_reannotate.json"
Q.PATH.write_text("[]")
Q.head_rows = lambda pid: {}
Q.findings = lambda e, ann=None, pid=None: []
Q.regressions = lambda e, n: []
A.landed = lambda ann, *rest, **kw: copy.deepcopy(ann)

for src in F.puzzle_files():
    puzzle = F.read_puzzle_file(src)
    cont = groups.leader_of(puzzle["entries"])
    clues = [e for e in puzzle["entries"] if entry_id(e) not in cont]
    if (len(clues) >= 6 and all(e.get("annotation") for e in clues)
            and not groups.also_clues(puzzle["entries"]) and not groups.off_grid(puzzle)
            and not any(e["clue"].get("missing") for e in clues)):
        break
ids = [entry_id(e) for e in clues]
aid, bid = ids[0], ids[1]
annotation.drop_retired_flags(puzzle)
path = tmp / src.name
path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

# HEAD's copy still carries the retired flag the first write of a run dropped from the file.
head = {entry_id(e): copy.deepcopy(e) for e in F.read_puzzle_file(path)["entries"]}
for e in head.values():
    if isinstance(e.get("annotation"), dict):
        e["annotation"].setdefault("features", {})["answerInScene"] = False
A.committed_entries = lambda p: copy.deepcopy(head)

def on_file():
    return {entry_id(e): e.get("annotation") for e in F.read_puzzle_file(path)["entries"]}
def committed_form(eid):
    one = {"entries": [copy.deepcopy(head[eid])]}
    annotation.drop_retired_flags(one)
    return one["entries"][0]["annotation"]
def redone(eid, text):
    ann = committed_form(eid)
    ann["explanation"] = {**(ann.get("explanation") or {}), "walkthrough": text}
    return ann
def nulls(*but):
    return {i: None for i in ids if i not in but}

for n in (1, 2, 3):
    A.apply(path, {aid: redone(aid, "Written by the run."), **nulls(aid)}, by="human")
    now = on_file()
    check(f"apply {n}: every clue the run nulled keeps the committed hint",
          all(now[i] == committed_form(i) for i in ids if i != aid))
    check(f"apply {n}: the clue it wrote stands",
          (now[aid].get("explanation") or {}).get("walkthrough") == "Written by the run.")

A.apply(path, nulls(), by="human")
check("a null takes back the run's own earlier write, and the committed hint returns",
      on_file()[aid] == committed_form(aid))

A.apply(path, {bid: {"withheld": "the clue as held is cut short"}, **nulls(bid)}, by="human")
now = on_file()
check("a withheld clue is blanked, by the run's word", now[bid] is None)
check("and the rest keep the committed hint", all(now[i] == committed_form(i) for i in ids if i != bid))

# A clue with no committed hint is the run's own: a null may still take it back.
head[aid].pop("annotation")
A.apply(path, nulls(), by="human")
check("a clue HEAD has no hint for takes the null", on_file()[aid] is None)

# annotate_check's preview, which says what the validator would give once the file applied, holds
# a hint on a null exactly as apply does: no "no annotation" error for a hinted clue. The file
# is put back as it started, every clue hinted.
puzzle = F.read_puzzle_file(src)
annotation.drop_retired_flags(puzzle)
path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
head = {entry_id(e): copy.deepcopy(e) for e in puzzle["entries"]}
A.committed_entries = lambda p: copy.deepcopy(head)
pending = tmp / "_ann.json"
pending.write_text(json.dumps({aid: redone(aid, "Written by the run."), **nulls(aid)}))
errs, warns = AC.preview(path, pending)
check("preview: nulls over committed hints leave no blank clue", not any("no annotation" in e for e in errs))
A.committed_entries = lambda p: None
errs, warns = AC.preview(path, pending)
check("preview, control: the same nulls with nothing committed are blanks", any("no annotation" in e for e in errs))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
