#!/usr/bin/env python3
# The mends read the clue as already corrected (a quoted misread; times-396).
#
#     python3 tests/test_clue_to_mend.py
#
# cryptic-21452 5A: the check that filed the run's row ("Clevis, a Carolinglan" ->
# "Clovis, a Carolingian") said OK; the burn's check, on the _ann file with its
# printedClue already filed, re-derived a one-word fix from the quotes against the
# row's SERVED text and filed it over the fuller correction, so the apply refused.
import _path  # puts tools/ on sys.path
import annotate_check as AC
import mend_misprinted_clue as M

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

SERVED = "Thus Clevis, a Carolinglan, holding all his eggs in one basket!"
PRINTED = "Thus Clovis, a Carolingian, holding all his eggs in one basket!"
row = [SERVED, PRINTED, "OCR misread: Clevis, Carolinglan"]
ann = {"def": "all his eggs in one basket", "wp": "hid<holding>([Thus Clovis, a Carolingian]OVISAC)"}
check("with a row filed the clue read is the printed one", AC.clue_to_mend(row, SERVED) == PRINTED)
check("with none it is the file's text", AC.clue_to_mend(None, SERVED) == SERVED)
check("a row that served a blank clue reads as its printed words", AC.clue_to_mend(["", PRINTED, "why"], "") == PRINTED)
check("against the corrected clue the quotes need no further mend", M.mend(ann, AC.clue_to_mend(row, SERVED), True) is None)

# times-396 26-across / 28-down: the run's printedClue is filed and off the _ann file, and the
# puzzle file still holds the feed's text until the hints apply. The mends that read the file's
# clue widened the cd() leaf and `def` back over the feed's "27 astern sen" and set the right
# misdirectedWord "robin" to "none" (the feed misread it "Rodin"), on every check.
import json
import tempfile
from pathlib import Path

STALE, FIXED = "Swindled. 27 astern sen", "Swindled."
tmp = Path(tempfile.mkdtemp())
puzzle_path = tmp / "times-396.json"
def light(number, direction, text, solution):
    return {"number": number, "direction": direction, "solution": solution,
            "clue": {"text": text, "enumeration": "6"}}
puzzle_path.write_text(json.dumps({"id": "times-396", "entries": [
    light(26, "across", STALE, "CONNED"), light(28, "down", "Rodin takes a bite", "ROBINS")]}))
rows = {"times-396/26-across": [STALE, FIXED, "Scan reads: the feed ran on into the next clue"],
        "times-396/28-down": ["Rodin takes a bite", "Robin takes a bite", "OCR misread: Rodin"]}
real_rows = AC.sharded_table.of_puzzle
AC.sharded_table.of_puzzle = lambda name, pid, data=None: (
    rows if name == "source_clue_wrong" else real_rows(name, pid, data))

def fresh():
    return {"26-across": {"def": "Swindled", "wp": "cd([Swindled])",
                          "notes": {"Swindled": "a whole-clue definition"}},
            "28-down": {"def": "bite", "wp": "cd([Robin takes a bite])",
                        "features": {"misdirectedWord": "robin"}}}
def texts(puzzle):
    return {AC.entry_id(e): e["clue"]["text"] for e in puzzle["entries"]}

check("corrected_puzzle: a filed row gives the corrected text",
      texts(AC.corrected_puzzle(puzzle_path, fresh())) == {"26-across": FIXED, "28-down": "Robin takes a bite"})
ann = fresh()
ann["28-down"]["printedClue"] = ["Robin takes a byte", "OCR misread: byte"]
check("corrected_puzzle: a printedClue in ann wins",
      texts(AC.corrected_puzzle(puzzle_path, ann))["28-down"] == "Robin takes a byte")

pending = tmp / "_ann.json"
pending.write_text(json.dumps(fresh()))
shapes = AC.mend_model_shapes(puzzle_path, pending)
after = json.loads(pending.read_text())
check("a filed correction: the narrow def stays narrow",
      not shapes.get("cdWhole") and after["26-across"]["def"] == "Swindled"
      and after["26-across"]["wp"] == "cd([Swindled])")
widened, dropped = AC.mend_misdirected_word(puzzle_path, pending)
check("a filed correction: misdirectedWord in the corrected clue is kept",
      not dropped and json.loads(pending.read_text())["28-down"]["features"]["misdirectedWord"] == "robin")

raise SystemExit(1 if fails else 0)
