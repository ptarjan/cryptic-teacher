#!/usr/bin/env python3
# Does a grade whose puzzle is never written leave tools/data/blind_misses.json as it was, and does its row stand
# while the write is judged, after a write, and for a second try at one?
#
#     python3 tests/test_miss_rollback.py
#
# Offline: a 3x3 grid under a temp root; puzzle_write.prepared (the gate) is a stub that refuses on request.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import io
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import apply_blog_answers
import carry_reprint_answers
import provenance
import puzzle_integrity
import puzzle_write
from _check import got_want_line as same, fails

ROOT = Path(tempfile.mkdtemp())
puzzle_write.ROOT = ROOT
MISSES = ROOT / "tools" / "data" / "blind_misses.json"
FILE = ROOT / "toughie-1.json"
FORMER = {"toughie-1": {"1-down": "COB"}, "toughie-2": {"1-across": "DOG"}}
during = []    # the ledger as each judged write saw it


def misses():
    return json.loads(MISSES.read_text())


def grid(answer, origin="model"):
    def entry(direction, word):
        return {"number": 1, "direction": direction, "position": {"x": 0, "y": 0}, "length": 3,
                "clue": {"text": f"clue {direction}", "enumeration": "3"}, "solution": word}
    return {"id": "toughie-1", "dimensions": {"cols": 3, "rows": 3}, "source": {"retrievedFrom": "blog"},
            "solutions": {"origin": origin, **({"model": "opus", "date": "2026-10-07"} if origin == "model" else {})},
            "entries": [entry("across", answer), entry("down", "CAB")]}


def gate(refuse):
    def prepared(path, puzzle, generator, dry_run, awaits, yielded):
        during.append(misses())
        if refuse:
            raise puzzle_integrity.RefusedWrite("refused", [])
        return puzzle
    puzzle_write.prepared = prepared


def start(former=FORMER):
    """A fresh ledger and nothing graded."""
    puzzle_write._GRADES.clear()
    during.clear()
    FILE.unlink(missing_ok=True)
    MISSES.parent.mkdir(parents=True, exist_ok=True)
    MISSES.write_text(json.dumps(former))


def graded(answer="CAT", ours="COT"):
    """A key's `answer` over our `ours` at 1 across."""
    new = grid(answer, "published")
    puzzle_write.grade_model_fill(new, {"1-across": ours}, held=grid(ours))
    return new


def write(new, refuse=False, **kw):
    gate(refuse)
    try:
        puzzle_write.write_puzzle_file(FILE, new, **kw)
        return "written"
    except puzzle_integrity.RefusedWrite:
        return "refused"


BOTH = {**FORMER, "toughie-1": {"1-down": "COB", "1-across": "COT"}}
write_shim, puzzle_write.write_shim = puzzle_write.write_shim, lambda dest, puzzle: None

start()
new = graded()
same("a grade adds its miss to the puzzle's row", misses(), BOTH)
same("a refused write", write(new, refuse=True), "refused")
same("had the row while it was judged", during, [BOTH])
same("and leaves the row that was there before the grade", misses(), FORMER)
same("tried again, it is written", write(new), "written")
same("with the row back for the judging", during[1], BOTH)
same("and the row stands", misses(), BOTH)
puzzle_write.ungrade("toughie-1")
same("a grade whose file is written is not taken back", misses(), BOTH)

start({})
write(graded(), refuse=True)
same("a puzzle with no row before has none after a refusal", misses(), {})

start()
graded(ours="COT")
new = graded(ours="CUT")
write(new, refuse=True)
same("two grades before one write: the row before the first comes back", misses(), FORMER)

start({"toughie-1": {"1-across": "CUT"}})
new = graded("CAT", "CAT")
same("a light got right now clears its old miss", misses(), {})
write(new, refuse=True)
same("and a refusal puts that miss back", misses(), {"toughie-1": {"1-across": "CUT"}})

start()
new = graded()
MISSES.write_text(json.dumps({"toughie-1": {"1-across": "CUT"}}))
puzzle_write.ungrade("toughie-1")
same("a row another process changed since is left", misses(), {"toughie-1": {"1-across": "CUT"}})

start()
new = graded()
same("a dry run", write(new, dry_run=True), "written")
same("leaves the grade for the write to come", misses(), BOTH)
write(new, refuse=True, dry_run=True)
same("refused or not", misses(), BOTH)
puzzle_write._ungrade_unwritten()
same("a process that ends with the puzzle unwritten leaves no row", misses(), FORMER)

start()
graded()
puzzle_write.ungrade("toughie-1")
write(grid("COT"))
same("a file that keeps our answer after all has no miss there", misses(), FORMER)


def failing(dest, puzzle):
    raise OSError("no shim")


start()
puzzle_write.write_shim = failing
try:
    write(graded())
    same("the shim's error is raised", "no error", "an error")
except OSError:
    pass
same("a step that fails after the file is written leaves its row", (FILE.exists(), misses()), (True, BOTH))
puzzle_write.write_shim = lambda dest, puzzle: None

# The callers that grade and may then leave the puzzle as it was.
check = provenance.check
for what, kw, faults, refuse, want in (
        ("a carry judged dry", {"dry_run": True}, (), False, FORMER),
        ("a carry the gate refuses", {}, (), True, FORMER),
        ("a carry with a provenance finding", {}, ("a finding",), False, FORMER),
        ("a carry that is written", {}, (), False, BOTH)):
    start()
    gate(refuse)
    # An earlier copy graded 1 down, so its miss is not this carry's to clear (provenance.model_answers).
    held = grid("COT")
    held["solutions"]["graded"] = {"1-down": "blog"}
    FILE.write_text(json.dumps(held))
    provenance.check = lambda p: list(faults) if p["solutions"]["origin"] == "published" else []
    try:
        done = carry_reprint_answers.write_carried("toughie-1", "toughie-9", grid("CAT", "published"), FILE,
                                                   err=io.StringIO(), **kw)
    finally:
        provenance.check = check
    same(f"{what}: whether it stands", done, not (refuse or faults))
    same(f"{what}: the ledger", misses(), want)

start()
gate(True)
post = {"link": "https://x/1", "date": "2026-10-08", "readings": [[["across", 1, "CAT"], ["down", 1, "CAB"]]]}
ours = {**grid("COT"), "number": 1, "date": "2026-10-07", "setter": "Elgar"}    # a Toughie prints its byline
same("a write-up's grade the gate refuses",
     apply_blog_answers.grade_post(FILE, copy.deepcopy(ours), [post], False, lambda line: None), "write refused")
same("leaves the row the puzzle had", misses(), FORMER)

puzzle_write.write_shim = write_shim
puzzle_write._GRADES.clear()
sys.exit(1 if fails else 0)
