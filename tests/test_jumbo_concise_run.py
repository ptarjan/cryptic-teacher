"""concise_run, held_replaced and mask_due of tools/gale_jumbo_read.py (plain script, no OCR)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj


def entry(n, way, text, length=5):
    return {"number": n, "direction": way, "length": length, "clue": {"text": text, "enumeration": f"({length})"},
            "annotation": {"x": 1}}


def puzzle(across, down):
    return {"entries": [entry(i + 1, "across", t) for i, t in enumerate(across)]
            + [entry(i + 1, "down", t) for i, t in enumerate(down)]}


LONG = "Cryptic wordplay clue that runs on for a good many words"
SHORT = "Rotating coupling"

good = puzzle([LONG] * 12, [LONG] * 12)
mixed = puzzle([LONG] * 12, [LONG] * 3 + [SHORT] * 10 + [LONG] * 2)
assert gj.concise_run(good) == []
run = gj.concise_run(mixed)
assert {(i, "down") for i in range(4, 14)} <= set(run) and not [k for k in run if k[1] == "across"], run
# a short clue among long ones, and "See N" pointers, are no run
assert gj.concise_run(puzzle([LONG, SHORT] * 8, ["See 4"] * 12)) == []

# the held file's column is replaced by the clean reading laid on the same lights
held = puzzle([LONG] * 12, [LONG] * 3 + [SHORT] * 10 + [LONG] * 2)
fixed = gj.held_replaced(held, puzzle([LONG + " a"] * 12, [LONG + " b"] * 15))
assert len(fixed) == 27 and all("annotation" not in e for e in held["entries"])
assert not gj.concise_run(held)
# a held file with no run, or a reading that has one, is left alone
assert gj.held_replaced(good, good) == {}
assert gj.held_replaced(puzzle([LONG] * 12, [LONG] * 15), mixed) == {}

# the stamp: a row of the committed list, or with clues outnumbering lights, is due until it carries maskFix
assert gj.mask_due({"file": "x.pdf", "lights": 60, "clues": 86, "version": gj.VERSION})
assert not gj.mask_due({"file": "x.pdf", "lights": 60, "clues": 61, "version": gj.VERSION})
assert not gj.mask_due({"file": "x.pdf", "lights": 60, "clues": 86, "maskFix": gj.MASK_FIX, "version": gj.VERSION})
print("ok")
