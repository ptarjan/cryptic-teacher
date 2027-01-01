#!/usr/bin/env python3
"""tools/unproved_answers.py lists a printed answer with an unknown word only where a crossing light has none."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from _check import got_want_line as check, fails
import unproved_answers


def light(number, direction, x, y, solution, enumeration):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(solution),
            "solution": solution, "clue": {"text": "c", "enumeration": enumeration}}


def puzzle(printed, **more):
    return {"id": "x-1", "solutions": {"origin": "model", "model": "m", "printed": printed, **more},
            "entries": [light(1, "across", 0, 0, "OLDSAYNIG", "3,6"), light(1, "down", 0, 0, "OAT", "3")]}


known = lambda w: w.lower() in ("old", "saying", "oat")
misread = {"1-across": "OLDSAYNIG"}
check("a printed answer over a blank crossing is listed",
      unproved_answers.unproved(puzzle(misread), known), [("1-across", "OLDSAYNIG", ["SAYNIG"], ["1-down"])])
check("not where the crossing is printed too",
      unproved_answers.unproved(puzzle({**misread, "1-down": "OAT"}), known), [])
check("nor where its words are known", unproved_answers.unproved(puzzle({"1-across": "OLDSAYING"}), known), [])
check("nor where a person read it off the print",
      unproved_answers.unproved(puzzle(misread, hand={"1-across": "2026-01-01"}), known), [])
sys.exit(1 if fails else 0)
