#!/usr/bin/env python3
"""paid_work: what a dropped run wrote is live, kept, stale or lost, and --keep's half puts the lost part where the next run looks."""
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import kept_fill
import paid_work as W


def entry(number, text, length, **more):
    return {"number": number, "direction": "across", "position": {"x": 0, "y": number}, "length": length,
            "clue": {"text": text, "enumeration": str(length)}, **more}


puzzle = {"entries": [entry(1, "Feline pet", 3, solution="CAT", annotation={"x": 1}), entry(2, "Barking pet", 3),
                      entry(3, "Farm bird", 3), entry(4, "Reworded since", 3)]}
wrote = {".json": {"1-across": {"answer": "CAT"}, "2-across": {"answer": "DOG"}, "3-across": {"answer": "HEN"},
                   "4-across": {"answer": "LONGER"}},
         ".ann.json": {"1-across": {"def": "Feline pet"}, "2-across": {"def": "Barking pet"},
                       "4-across": {"def": "As it was"}}}
kept = {".json": {"3-across": {"answer": "HEN"}}, ".ann.json": {}}
lost, stale = W.missing(wrote, puzzle, kept)
assert lost == {".json": {"2-across": {"answer": "DOG"}}, ".ann.json": {"2-across": {"def": "Barking pet"}}}, lost
assert stale == 2, stale

with tempfile.TemporaryDirectory() as tmp:
    home, store = Path(tmp) / "kept", Path(tmp) / "salvage"
    W.keep("x-1", lost, kept, puzzle, home)
    assert set(json.loads((home / "x-1.json").read_text())) == {"2-across", "3-across"}, "what was kept stays"
    assert (home / "x-1.reuse").read_text().strip() == kept_fill.digest(puzzle)
    assert W.missing(wrote, puzzle, {s: W.read(home / f"x-1{s}") for s in W.KINDS})[0] == {}, "kept is not lost"
    other = {".json": {"4-across": {"answer": "LONGER"}}, ".ann.json": {}}
    W.keep("x-2", lost, other, puzzle, home)
    assert not (home / "x-2.reuse").exists(), "kept work about other clues is not handed to the next run"

    for stamp, answer in (("20260101T000000Z", "OLD"), ("20260301T000000Z", "DOG"), ("20260302T000000Z", "")):
        (store / "x-1" / stamp).mkdir(parents=True)
        (store / "x-1" / stamp / "fill.json").write_text(json.dumps({"2-across": {"answer": answer}, "partial": []}))
    got = W.salvaged(1769904000, store)   # 1 Feb 2026
    assert got == {"x-1": {".json": {"2-across": {"answer": "DOG"}}, ".ann.json": {}}}, got

clues_only = {"clues": {"across": [{"clue": {"text": "Barking pet"}, "length": 3}], "down": []}}
assert W.fits("7-across", {"def": "Barking pet"}, ".ann.json", clues_only)
assert not W.fits("7-down", {"def": "Barking pet"}, ".ann.json", clues_only)

batches = {"b": {"sent": 10, "puzzles": {"x-1": {"clues": 30, "outcome": "moved"}, "x-2": {"clues": 9, "outcome": "landed"},
                                         "x-3": {"clues": 0, "outcome": "not_back"}}},
           "old": {"sent": 1, "puzzles": {"x-4": {"clues": 5, "outcome": "not_landed"}}}}
assert W.unlanded(batches, 5) == {"x-1": 30}
print("ok")
