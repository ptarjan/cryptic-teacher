#!/usr/bin/env python3
# themeClue: the entry whose clue states the theme, filed by hand on a themed
# puzzle that prints no preamble. It lets a block with no clue words stand as
# a preamble would, must name a worded entry, re-queues a recorded annotate
# failure, survives clues-only promotion, and no annotation may set or change it.
# Grants quoting it let the clues they name go undefined, and no others; a puzzle
# that has one never awaits a preamble.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import copy
from pathlib import Path
import apply_annotations
import clues_only
import failed_inputs
import puzzle_integrity
import puzzle_schema
import validate_annotations as v
import validate_committed as vc

import annotation

ENTRY = {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 7,
         "clue": {"text": "Instrument: zero on", "enumeration": "7"}, "solution": "BASSOON"}
# BASS is the theme's piece: no clue word gives it.
ANN = annotation.from_model({"def": "Instrument", "wp": "BASS + [zero]O + [on]ON",
                             "explanation": {"walkthrough": "w"}}, ENTRY)


def puzzle(**top):
    p = {"id": "nation-1", "number": 1, "date": "2020-01-01",
         "dimensions": {"rows": 1, "cols": 7},
         "source": {"url": "https://example.com/1"}, "solutions": {"origin": "official"},
         **top, "entries": [{**ENTRY, "annotation": copy.deepcopy(ANN)}]}
    return puzzle_schema.order(p)


def block_errors(p):
    return [e for e in v.validate_puzzle(p)[1] if "clueFragment" in e]


fails = 0
def check(name, ok, got=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else got)


got = block_errors(puzzle())
check("bare block without preamble or themeClue is refused", bool(got), got)
got = block_errors(puzzle(preamble="Five answers start with a fish."))
check("bare block with a preamble stands", not got, got)
got = block_errors(puzzle(themeClue="1-across"))
check("bare block with a themeClue stands", not got, got)
check("theme_source cites the clue", v.theme_source(puzzle(themeClue="1-across")) == "1-across")
check("schema takes an entry id", not [e for e in puzzle_schema.validate(puzzle(themeClue="1-across")) if "themeClue" in e])
check("schema refuses the short tag", any("themeClue" in e for e in puzzle_schema.validate(puzzle(themeClue="1A"))))

flags = []
puzzle_integrity.check_theme_clue(puzzle(themeClue="9-down"), flags)
check("integrity refuses an id the puzzle lacks", bool(flags), flags)
flags = []
puzzle_integrity.check_theme_clue(puzzle(themeClue="1-across"), flags)
check("integrity takes a worded entry", not flags, flags)

# An undefined answer needs a grant that names its clue.
UNDEFINED = annotation.from_model({"wp": "BASS + [zero]O + [on]ON", "definedByPreamble": True,
                                   "explanation": {"walkthrough": "w"}}, ENTRY)
GRANT = [{"grants": ["noDefinition"], "clues": ["1-across"], "words": "Instrument: zero"}]


def undefined(**top):
    p = puzzle(**top)
    p["entries"][0]["annotation"] = copy.deepcopy(UNDEFINED)
    return p


def undefined_errors(p):
    return [e for e in v.validate_puzzle(p)[1] if "definedByPreamble" in e]


got = undefined_errors(undefined(themeClue="1-across", preambleGrants=GRANT))
check("a clue the theme clue's grant names may be undefined", not got, got)
got = undefined_errors(undefined(themeClue="1-across", preambleGrants=[{**GRANT[0], "clues": ["2-down"]}]))
check("a clue it does not name is refused", bool(got) and "1-across" in got[0], got)
got = undefined_errors(undefined(themeClue="1-across"))
check("a themeClue with no grant licenses nothing", bool(got), got)

import await_preamble
lacking = undefined()
check("the undefined answer is one left to a preamble", await_preamble.left_to_preamble(lacking) == ["1A"])
check("a puzzle with a themeClue is not read as lacking its preamble",
      await_preamble.which(Path("t-1.json"), undefined(themeClue="1-across")) == [])

# Marking it fails, and so does a mark the write drops, whatever drops it.
real_io = await_preamble.puzzle_paths.find, await_preamble.read_puzzle_file, await_preamble.write_puzzle_file
await_preamble.list_quoted = lambda pid: None


def mark(top, dropped):
    """main()'s exit code marking a puzzle, whose write drops the mark if `dropped`."""
    disk = {"p": puzzle(**top)}

    def write(path, p):
        disk["p"] = {k: x for k, x in p.items() if not (dropped and k == "awaitsPreamble")}
        return path
    await_preamble.puzzle_paths.find = lambda pid: Path("t-1.json")
    await_preamble.read_puzzle_file = lambda path: copy.deepcopy(disk["p"])
    await_preamble.write_puzzle_file = write
    try:
        return await_preamble.main(["nation-1"])
    finally:
        (await_preamble.puzzle_paths.find, await_preamble.read_puzzle_file, await_preamble.write_puzzle_file) = real_io


check("a puzzle with no preamble is marked", mark({}, False) == 0)
check("one with a themeClue is not", mark({"themeClue": "1-across"}, False) == 1)
check("a mark that does not stick is a failure", mark({}, True) == 1)

# A rewrite that brings no theme clue loses the grants that quote it.
import fetch_puzzle
old = {"themeClue": "1-across", "preambleGrants": GRANT}
new = {"themeClue": "1-across"}
fetch_puzzle.keep_reading(old, new)
check("the grants stay with their theme clue", new.get("preambleGrants") == GRANT, new)
new = {}
fetch_puzzle.keep_reading(old, new)
check("and go without it", "preambleGrants" not in new, new)

# The annotator may not add, change or drop it.
real = vc.committed_top
for head, now, want in ((None, "1-across", True), ("1-across", None, True),
                        ("1-across", "1-across", False), (None, None, False)):
    vc.committed_top = lambda path, h=head: puzzle(**({"themeClue": h} if h else {}))
    errs = []
    v.check_hand_filed_unchanged(puzzle(**({"themeClue": now} if now else {})), Path("x"), errs)
    check(f"HEAD {head} -> run {now} refused={want}", bool(errs) == want, errs)
vc.committed_top = real

apply_annotations.read_puzzle_file = lambda path: puzzle()
try:
    apply_annotations.apply(Path("t-1.json"), {"1-across": None, "themeClue": "1-across"})
    check("apply refuses a themeClue key", False)
except SystemExit as err:
    check("apply refuses a themeClue key", "themeClue" in str(err), err)

# Filing it changes the failed-inputs hash, so a withdrawn run is due again.
before = failed_inputs.input_hash("t-1", ("puzzle", puzzle()))
after = failed_inputs.input_hash("t-1", ("puzzle", puzzle(themeClue="1-across")))
check("filing themeClue changes the failed-inputs hash", before != after)

# A clues-only record's themeClue reaches the grid puzzle, or refuses.
built = puzzle()
record = {"source": {"acquiredOn": "2026-10-13"}}
built["source"] = {"url": "https://example.com/1"}
clues_only.builder = lambda r: (lambda r, a: (copy.deepcopy(built), []))
p, probs = clues_only.promote({**record, "themeClue": "1-across"}, {})
check("promote carries themeClue", p and p.get("themeClue") == "1-across", probs)
p, probs = clues_only.promote({**record, "themeClue": "4-down"}, {})
check("promote refuses an id the grid lacks", p is None and probs, probs)
if fails:
    raise SystemExit(fails)
print("all themeClue checks passed")
