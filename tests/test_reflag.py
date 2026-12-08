#!/usr/bin/env python3
# tools/reflag.py asks again for a clue's two wit flags, and annotate_check asks a run that left one out.
#
#     python3 tests/test_reflag.py
#
# The model is a stub: its replies are parsed, a puzzle it leaves a clue of out is asked again
# (TRIES times, no more), the ledger is where the next run starts, and what is
# written changes the two flags and nothing else, never on a clue re-annotated since.
import _path  # puts tools/ on sys.path
import copy
import json
import os
import tempfile
from pathlib import Path

home = tempfile.TemporaryDirectory()
os.environ["CT_WORKTREE_ROOT"] = home.name

import annotate_check
import reflag
from fetch_puzzle import read_puzzle_file

fails = 0


def check(name, want, got):
    global fails
    fails += want != got
    print(("ok  " if want == got else "FAIL"), name, "" if want == got else f"wanted {want!r}, got {got!r}")


check("the prompt's flag block is found", True, "aptDefinition" in reflag.flags_text() and "BARNACLE" in reflag.flags_text())
check("replies are read, chatter is not", {1: (None, False), 2: ("pun", True), 13: ("absurd", False)},
      reflag.parse("Here you are:\n1 | - | none | false\n2 | no pun, true to life | pun | true\n**13** | a | absurd | false\nclue 4 is fun\n"))

fixture = Path(__file__).resolve().parent.parent / "tools" / "fixtures" / "quiptic-619.json"
puzzle = read_puzzle_file(fixture)
asks = reflag.ask_about(puzzle)
check("some clues are asked about, not all", True, 0 < len(asks) < sum(1 for _ in reflag.holders(puzzle)))

reflag.resolve_puzzle = lambda pid: fixture
reflag.QUEUE = Path(home.name) / "queue.json"
reflag.QUEUE.write_text(json.dumps({"quiptic": [619], "times": [7, 9]}))
check("newest first, the series in turn", ["quiptic-619", "times-9", "times-7"], list(reflag.queued()))
reflag.QUEUE.write_text(json.dumps({"quiptic": [619]}))

calls = []


def short(text):
    calls.append(text)
    return "1 | - | pun | true", 0.01


for _ in range(4):
    reflag.run(5, 1, short)
check("a puzzle short of replies is asked about TRIES times", reflag.TRIES, len(calls))
reflag.ledger_path().unlink()


def full(text):
    calls.append(text)
    return "\n".join(f"{n} | - | pun | true" for n in range(1, text.count("\n") + 2)), 0.01


calls.clear()
for _ in range(2):
    reflag.run(5, 1, full)
check("an answered puzzle is not asked about again", 1, len(calls))
row = next(reflag.ledger())
check("every clue asked about is answered", {eid for eid, _, _ in asks}, set(row["flags"]))


def broken(text):
    calls.append(text)
    raise RuntimeError("window spent")


reflag.ledger_path().unlink()
check("a failed call leaves no row and no miss", (0, []), (reflag.run(5, 1, broken), list(reflag.ledger())))

new = copy.deepcopy(puzzle)
first = asks[0][0]
byid = dict(reflag.holders(new))
byid[first]["annotation"]["explanation"] = {"surface": "Redone since."}
reflag.put(new, row["flags"])
old = dict(reflag.holders(puzzle))
for eid, h in reflag.holders(new):
    f = h["annotation"]["features"]
    if eid in row["flags"] and eid != first:
        check(f"{eid}: flags written", ("pun", True), (f.get("joke"), f["aptDefinition"]))
        check(f"{eid}: nothing else moved", reflag.key(old[eid]["annotation"]), reflag.key(h["annotation"]))
    else:
        check(f"{eid}: left alone", old[eid]["annotation"]["features"], f)

pending = Path(home.name) / "_ann_x.json"
pending.write_text(json.dumps({
    "1-across": {"def": "a", "wp": "[b]C", "joke": "none", "aptDefinition": False},
    "2-down": {"def": "a", "wp": "[b]C", "joke": "pun"},
    "3-down": {"def": ["a", "b"], "features": {"aptDefinition": True, "joke": None}},
    "4-down": {"def": "a", "wp": "[b]C"}, "5-down": None, "6-down": {"withheld": "unsound"}}))
check("annotate_check names the flags left out", {"2-down": ["aptDefinition"], "4-down": ["joke", "aptDefinition"]},
      annotate_check.unflagged(pending))

home.cleanup()
raise SystemExit(1 if fails else 0)
