#!/usr/bin/env python3
# A puzzle answered in another alphabet (`alphabet`: Listener 508 is solved in Greek): the checks and the app take the
# same letters, and a puzzle without the key is read as before.
#
#     python3 tests/test_alphabet.py
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)
import apply_solution
import puzzle_integrity
import puzzle_schema
import reopen_answers
import source_rows
from _check import got_want_below as same, fails

GREEK = {"id": "x", "alphabet": "greek"}
CAPITALS = "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"

same("the capitals and nothing else", "".join(c for c in map(chr, range(0x3000)) if source_rows.is_grid_answer(c, GREEK)),
     CAPITALS)
same("a plain puzzle holds none", [source_rows.is_grid_answer(w, {}) for w in ("ΝΑΙ", "YES")], [False, True])
same("an answer is held in capitals, without accents", apply_solution.as_held(GREEK, "Καππαδόκην ᾄδεις"), "ΚΑΠΠΑΔΟΚΗΝΑΔΕΙΣ")
same("a plain puzzle's as before", apply_solution.as_held({}, "Popular front"), "POPULARFRONT")
same("the schema knows the same alphabets", puzzle_schema.SCHEMA["properties"]["alphabet"]["enum"],
     sorted(source_rows.ALPHABETS))


def flags(**keys):
    out = []
    puzzle_integrity.check_alphabet({"id": "x", **keys}, out)
    return len(out)


same("a sound key, and none", (flags(alphabet="greek"), flags()), (0, 0))
same("an unknown alphabet", flags(alphabet="klingon"), 1)
for key in ("numeric", "digits", "symbols", "lettersAsNumbers"):
    same(f"never beside {key}", flags(alphabet="greek", **{key: True}), 1)

LIGHT = {"number": 1, "direction": "across"}
ran = {**GREEK, "solutions": {"origin": "model", "model": "opus"}, "entries": [{**LIGHT, "solution": "ΝΑΙ"}]}
same("a run's answers come with their alphabet",
     reopen_answers.with_runs_answers({"id": "x", "entries": [dict(LIGHT)]}, ran).get("alphabet"), "greek")

# The app: what each character typed gives, in a Greek puzzle and in a plain one.
APP = """
import { S } from "./web/app/state.js";
import { squareChars, squareKey } from "./web/app/text.js";
const typed = (puzzle, keys) => { S.P = puzzle; return keys.map((k) => (squareKey(k) ? squareChars(k) : "")); };
const every = Array.from({ length: 0x3000 }, (_, i) => String.fromCharCode(i));
const latin = [..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"];
console.log(JSON.stringify({
  every: typed({ alphabet: "greek" }, every), latin: typed({ alphabet: "greek" }, latin),
  odd: typed({ alphabet: "greek" }, ["ά", "ς", "a", "Q", "1", "Tab", "ArrowLeft"]),
  plain: typed({}, ["a", "Z", "α", "É", "1", "Tab"]),
  pasted: (S.P = { alphabet: "greek" }, squareChars("Καππαδόκην")),
}));
"""
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True,
                                text=True).stdout)
same("the app takes the same letters as the checks", "".join(sorted(set("".join(app["every"])))), CAPITALS)
same("Latin keys reach each of them", "".join(sorted(set("".join(app["latin"])))), CAPITALS)
same("accents, a final sigma, Latin keys and no others", app["odd"], ["Α", "Σ", "Α", "", "", "", ""])
same("a plain puzzle types as before", app["plain"], ["A", "Z", "", "", "", ""])
same("pasted text", app["pasted"], "ΚΑΠΠΑΔΟΚΗΝ")
same("a typed key goes in as its letter", bool(re.search(r"typeLetter\(squareChars\(k\)\)",
                                                         Path("web/app/typing.js").read_text(encoding="utf-8"))), True)

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
