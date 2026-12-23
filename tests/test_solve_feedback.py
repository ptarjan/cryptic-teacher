#!/usr/bin/env python3
# Does a solve that fails for its grid get told which clue is at fault, and does
# a run that wrote no fill say why?
#
#     python3 tests/test_solve_feedback.py
#
# Real cases: book-12017 (the ledger's "16 down answers for 17 down clues"),
# book-24002 (a solved book grid, its answers re-entered with one wrong), and
# the last lines of the canberra runs parked 10-10..13 as "- **GUESS:** none".
import json
import os
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import clues_only
import failed_inputs
import solve_feedback as sf
import reconstruct_grid
import _solved
# The searches are the same every push: their answers are kept (tests/_solved.py says by what).
reconstruct_grid.reconstruct = _solved.keeping(reconstruct_grid, "reconstruct")

ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp())

# --- a run that wrote no fill -------------------------------------------------
for chatter in ("- **GUESS:** none", "- **GUESS:** none.", "GUESS: none"):
    why = sf.why_no_fill("Solved and annotated.\n\n" + chatter + "\n")
    assert why.startswith("run wrote no fill: "), why
    assert "never written" in why and "none" in why, why
    assert not failed_inputs.TRANSIENT.search(why), "a finished run's silence is the run's, recorded"
assert sf.why_no_fill("").startswith("run wrote no fill: run timed out")
assert failed_inputs.TRANSIENT.search(sf.why_no_fill("")), "a timeout is transient and never recorded"
assert failed_inputs.TRANSIENT.search(sf.why_no_fill("You've hit your weekly limit"))
assert "ran out of turns" in sf.why_no_fill("Error: Reached max turns (30)")
assert "refused" in sf.why_no_fill("I can't help with that request.")

# --- the grid refused: which clue lacks an answer -----------------------------
# A fixed list, not the held file: book-12017's has since lost the junk 17th clue.
record = {"dimensions": {"cols": 15, "rows": 15}, "clues": {
    d: [{"clue": {"text": f"{d} {i}", "enumeration": str(n)}, "length": n} for i, n in enumerate(lens)]
    for d, lens in (("across", [8, 6, 5, 9, 7, 7, 4, 10, 10, 4, 7, 7, 9, 5, 6, 8]),
                    ("down", [8, 5, 14, 7, 7, 9, 6, 4, 14, 9, 8, 7, 7, 6, 5, 4, 4]))}}
clues_only.read = lambda pid, root=None: record if pid == "book-12017" else None
verdict = tmp / "verdict"
verdict.write_text("book-12017: REJECTED, held clues-only, nothing written:\n"
                   "  no single grid holds these answers: 16 down answers for 17 down clues\n")
down = record["clues"]["down"]
skip = 5
fill = {"across": ["A" * sf._length(l) for l in record["clues"]["across"]],
        "down": ["B" * sf._length(l) for i, l in enumerate(down) if i != skip]}
# make the dropped clue's length differ from its neighbour's so the shift shows
assert len(fill["down"]) == 16
fillpath = tmp / "fill.json"
fillpath.write_text(json.dumps(fill))
note = sf.mend("book-12017", fillpath, verdict)
assert "down: you gave 16 answers for 17 clues" in note, note
lengths = [sf._length(l) for l in down]
first = next(i for i in range(16) if len(fill["down"][i]) != lengths[i])
assert f"down clue {first + 1}:" in note, (first, note)
assert "left that clue out" in note and "check-only" in note
(tmp / "other").write_text("  26-across: no definition given\n")
assert sf.mend("book-12017", fillpath, tmp / "other") == "", "only a grid refusal gets this feedback"

# --- the grid refused: which answer clashes -----------------------------------
puzzle = json.loads((ROOT / "puzzles/book/2012/book-24002.json").read_text())
ents = sorted(puzzle["entries"], key=lambda e: (e["direction"] != "across", e["number"]))
rec = {"dimensions": puzzle["dimensions"], "clues": {
    d: [{"clue": e["clue"], "length": e["length"]} for e in ents if e["direction"] == d]
    for d in ("across", "down")}}
good = {d: [e["solution"] for e in ents if e["direction"] == d] for d in ("across", "down")}
clues_only.read = lambda pid, root=None: rec if pid == "book-24002" else None
bad = {d: list(v) for d, v in good.items()}
wrong = bad["down"][2]
bad["down"][2] = {"answer": ("Q" if wrong[0] != "Q" else "Z") + wrong[1:], "guess": True}
(tmp / "bad.json").write_text(json.dumps(bad))
verdict.write_text("  no single grid holds these answers: the search found no grid\n")
note = sf.mend("book-24002", tmp / "bad.json", verdict)
assert "down clue 3" in note, note

short = {d: list(v) for d, v in good.items()}
short["across"][1] = short["across"][1][:-1]
(tmp / "short.json").write_text(json.dumps(short))
note = sf.mend("book-24002", tmp / "short.json", verdict)
assert "wrong length" in note and "across clue 2" in note, note
# --- a filed grid the answers fill no way of (genius-242) ------------------------
import jigsaw_fit
named = jigsaw_fit._unplaceable(["ABCDE", "FGHIJ", "KLM"], [(0, 0, 5, "across"), (0, 1, 4, "down")])
assert "2 answers of 5 letters (ABCDE, FGHIJ) for 1 such lights" in named and "1 lights of 4 letters" in named, named
verdict.write_text("  the answers fill no way of the printed grid's lights; 2 answers of 5 letters (ABCDE, FGHIJ) for 1 such lights\n")
note = sf.mend("genius-242", tmp / "fill.json", verdict)
assert "ABCDE, FGHIJ" in note and "check-only" in note, note
print("ok")

# --- a linked answer's share is no wrong length (nation-3159) ---------------------
# The leader holds no length: its count is the whole answer's, split with "See" lights.
linked = {"clues": {"across": [{"clue": {"text": "They're funny!", "enumeration": "8"}},
                               {"clue": {"text": "See 18"}, "length": 4}], "down": []}}
assert sf._length_problems(linked, {"across": ["COME", "DIES"]}) == []
assert "at most 8" in sf._length_problems(linked, {"across": ["COMEDIESX", "DIES"]})[0]

# --- a filer's block-run cap is searched first, and lifted only when nothing fits it ---
ran = []
real_unique, real_cache = reconstruct_grid.unique_grid, clues_only.GRID_CACHE
clues_only.GRID_CACHE = tmp / "grids"
two = {"dimensions": {"cols": 15, "rows": 15}, "clues": {"across": [{"length": 3}], "down": [{"length": 3}]}}
words = {"across": ["CAT"], "down": ["COT"]}
for answer, caps in ((["#"], [5]), (None, [5, None])):
    ran.clear()
    reconstruct_grid.unique_grid = lambda spec, **kw: ran.append(kw["max_black_run"]) or (
        answer, None if answer else "the search found no grid")
    clues_only.derive_grid(two, words, max_nodes=len(caps), max_black_run=5)
    assert ran == caps, ran
reconstruct_grid.unique_grid, clues_only.GRID_CACHE = real_unique, real_cache
