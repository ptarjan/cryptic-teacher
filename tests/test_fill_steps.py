#!/usr/bin/env python3
"""An answer altered in several steps: a fill states the words between ("via"), each step is held to what the preamble
says, and --check-only refuses whatever the write would."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import apply_solution as fill_tool
from _check import want_got_args as check, fails

SAID = "Some answers are anagrammed, others entered with a misprint of one letter. Fit an extra letter into one cell."
FULL = [{"grants": ["fullSquares"], "words": "Fit an extra letter into one cell"}]
P = {"id": "made-1", "preamble": SAID, "preambleGrants": FULL, "entries": []}


def steps(frm, via, entered, split=None, **top):
    alteration, why = fill_tool.altered({**P, **top}, "1-across", frm, entered, via, split)
    return why or [(s["op"], s.get("gives")) for s in alteration["steps"]]


check("an anagram, then a letter in a corner", [("anagram", "TEAM"), ("insertion", None)], steps("MATE", ["TEAM"], "STEAM", "ST/E/A/M"))
check("a misprint, then a letter in a corner", [("substitution", "MATS"), ("insertion", None)], steps("MATE", ["MATS"], "MASTS", "M/A/ST/S"))
check("one step needs no words between", [("anagram", None)], steps("MATE", None, "TEAM"))
got = steps("MATE", None, "STEAMS")
check("two steps not stated", True, "no alteration turns" in got and '"via"' in got or got)
check("a step no op makes", True, "turns MATE into DOG" in (got := steps("MATE", ["DOG"], "DOGS")) or got)
check("two letters changed is no misprint", True, "does not state" in (got := steps("MATE", ["MUTT"], "MUTTS", "M/U/T/TS")) or got)
PLAIN = {"preamble": "Some answers are anagrammed.", "preambleGrants": []}
check("a step the preamble does not state", True, "does not state" in (got := steps("MATE", ["TEAM"], "STEAM", **PLAIN)) or got)
check("nor by the grant, where no square takes the letter", True, "does not state" in (got := steps(
    "MATE", ["TEAM"], "STEAM", preamble="Some answers are anagrammed.")) or got)
check("by the grant alone, where one does", [("anagram", "TEAM"), ("insertion", None)], steps(
    "MATE", ["TEAM"], "STEAM", "ST/E/A/M", preamble="Some answers are anagrammed."))

ROWS = ("CAB", "ORE", "TEN")
WORDS = {**{f"{n}-across": w for n, w in zip((1, 4, 5), ROWS)}, **{f"{n}-down": "".join(c) for n, c in zip((1, 2, 3), zip(*ROWS))}}
AT = {"1-across": (0, 0), "4-across": (0, 1), "5-across": (0, 2), "1-down": (0, 0), "2-down": (1, 0), "3-down": (2, 0)}


def run(change=None, gate=None):
    """What --check-only prints for the 3x3 fill, with `change` merged into 1 across and `gate` raised by the write."""
    puzzle = {"id": "listener-99999", "number": 99999, "name": "Made up", "preamble": SAID, "dimensions": {"cols": 3, "rows": 3}, "solutions": {"origin": "unsolved"},
              "entries": [{"number": int(i.split("-")[0]), "direction": i.split("-")[1], "position": dict(zip("xy", AT[i])), "length": 3,
                           "clue": {"text": f"Clue for {i}", "enumeration": "3"}} for i in WORDS]}
    given = {i: {"answer": w, "definition": f"Clue for {i}"} for i, w in WORDS.items()}
    given["1-across"].update(change or {})
    asked = []

    def write(path, puzzle, generator=None, dry_run=False):
        asked.append(dry_run)
        if gate:
            raise ValueError(gate)
    out, held = io.StringIO(), (fill_tool.resolve_puzzle, fill_tool.write_puzzle_file, sys.argv)
    with tempfile.TemporaryDirectory() as tmp:
        path, fill = Path(tmp) / "made-1.json", Path(tmp) / "fill.json"
        path.write_text(json.dumps(puzzle))
        fill.write_text(json.dumps(given))
        fill_tool.resolve_puzzle, fill_tool.write_puzzle_file = lambda n: path, write
        sys.argv = ["apply_solution.py", "made-1", "--fill", str(fill), "--check-only"]
        try:
            with contextlib.redirect_stdout(out):
                fill_tool.main()
        except SystemExit as e:
            print(e.code, file=out)
        finally:
            fill_tool.resolve_puzzle, fill_tool.write_puzzle_file, sys.argv = held
    return out.getvalue(), asked


said, asked = run()
check("a sound fill passes, and the gate was asked with nothing written", (False, [True]), ("REJECTED" in said, asked))
said, asked = run({"from": "BUDGET"})
check("--check-only refuses an alteration no step makes", (True, []), ("no alteration turns BUDGET into CAB" in said or said, asked))
check("--check-only says what the write gate would", True, "the gate says no" in (got := run(gate="the gate says no")[0]) or got)
check("via with no from", True, 'gives no "from"' in (got := run({"via": ["BAC"]})[0]) or got)

if fails:
    raise SystemExit(len(fails))
print("all stated step checks passed")
