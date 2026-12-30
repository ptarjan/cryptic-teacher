#!/usr/bin/env python3
# `alphabet: {"some": "russian"}` (Listener 3126, "Russian Revolution"): some answers are entered in translation, in Russian
# capitals, across English ones. A letter that looks like a Latin one is held as that letter, so the crossings agree; the page
# has a key for each of the others. No other puzzle takes such a letter.
#
#     python3 tests/test_mixed_alphabet.py
import _path  # puts tools/ on sys.path
import json
import os
import subprocess
import sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import apply_solution
import az_letters
import failed_inputs
import puzzle_integrity
import puzzle_schema
import source_rows
from _check import got_want_below as same, fails

SOME = {"id": "x", "title": "Russian Revolution", "preamble": "Words can move in translation.",
        "alphabet": {"some": "russian", "words": "Russian Revolution"}}
PLAIN = {"id": "x", "preamble": SOME["preamble"]}
RUSSIAN = "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
OWN = "БГДЖЗИЙЛПФЦЧШЩЪЫЬЭЮЯ"     # those that look like no Latin letter

held = apply_solution.as_held(SOME, RUSSIAN)
same("each Russian capital has a square, a look-alike as the Latin letter", held, "AБBГДEЖЗИЙKЛMHOПPCTYФXЦЧШЩЪЫЬЭЮЯ")
same("small letters, and \u0401 as \u0415", apply_solution.as_held(SOME, "сарай, ёж"), "CAPAЙEЖ")
same("an English answer as ever", apply_solution.as_held(SOME, "Caf\u00e9 au lait"), "CAFEAULAIT")
same("a plain puzzle holds none", (apply_solution.as_held(PLAIN, "САРАЙ"), source_rows.is_grid_answer("CAPAЙ", PLAIN)), ("", False))
same("the squares take A-Z and those letters alone",
     "".join(c for c in map(chr, range(0x3000)) if source_rows.is_grid_answer(c, SOME)), "ABCDEFGHIJKLMNOPQRSTUVWXYZ" + OWN)
same("a wholly Greek puzzle is not mixed", (source_rows.mixed_alphabet({"alphabet": "greek"}), source_rows.own_alphabet(SOME)), (None, None))
same("the schema knows the same alphabets", puzzle_schema.SCHEMA["properties"]["alphabet"]["anyOf"][1]["properties"]["some"]["enum"],
     sorted(az_letters.MIXED))


def made(frm, entered, puzzle=SOME):
    return (apply_solution.altered(puzzle, "1-across", frm, apply_solution.as_held(puzzle, entered))[0] or {}).get("steps")


same("SHED goes in as its Russian", made("SHED", "САРАЙ"), [{"op": "translation"}])
same("a word whose Russian all looks Latin too", made("CAT", "КОТ"), [{"op": "translation"}])
same("a word turned round is turned round", made("STOP", "POTS"), [{"op": "reversal"}])
same("no translation where the puzzle says none", made("SHED", "CAPAX", PLAIN), None)

# САРАЙ across CAT down, in the square both print C; and across YAK, whose K it does not have
def light(number, direction, x, y, solution, frm=None):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(solution), "clue": {"text": "A clue"},
            "solution": solution, **({"alteration": {"from": frm, "steps": [{"op": "translation"}]}} if frm else {})}


grid = {**SOME, "dimensions": {"cols": 5, "rows": 3}, "entries": [light(1, "across", 0, 0, "CAPAЙ", "SHED"), light(1, "down", 0, 0, "CAT")]}
crossed = apply_solution.check_fill(grid, {"1-across": "САРАЙ", "1-down": "CAT"})
same("a Russian light crosses an English one", (crossed[1], crossed[2]), (1, []))
same("... and a wrong one still clashes", len(apply_solution.check_fill(grid, {"1-across": "САРАЙ", "1-down": "BAT"})[2]), 1)


def flags(puzzle, *entries):
    out = []
    p = {**puzzle, "entries": list(entries)}
    puzzle_integrity.check_alphabet(p, out)
    puzzle_integrity.check_alterations(p, out)
    return [why for _, _, why in out]


same("a sound puzzle", flags(SOME, *grid["entries"]), [])
same("one still unsolved", flags(SOME, {**light(1, "across", 0, 0, "ABC"), "solution": None}), [])
same("words neither the title nor the preamble prints", ["neither the title" in w for w in flags(
    {**SOME, "alphabet": {"some": "russian", "words": "in Cyrillic"}}, *grid["entries"])], [True])
viewed = {**{k: v for k, v in SOME.items() if k != "title"}, "name": "Listener crossword No 3,126: Russian Revolution"}
same("the audit's view has the title in its name", flags(viewed, *grid["entries"]), [])
same("an unknown alphabet", ["`some` is one of" in w for w in flags({**SOME, "alphabet": {"some": "klingon", "words": "Russian"}})], [True])
same("Russian letters in an answer nobody translated", ["no answer entered in translation" in w for w in flags(
    SOME, grid["entries"][0], light(2, "down", 1, 0, "AЙ"))], [True])
same("the key with no such answer", ["drop the key" in w for w in flags(SOME, light(1, "down", 0, 0, "CAT"))], [True])
same("the step without the key", ["does not say some" in w for w in flags(PLAIN, light(1, "across", 0, 0, "KOT", "CAT"))], [True])
same("never beside symbols", ["beside symbols" in w for w in flags({**SOME, "symbols": True}, *grid["entries"])], [True])

hashes = [failed_inputs.input_hash("x", ("puzzle", p)) for p in (PLAIN, {**PLAIN, "alphabet": SOME["alphabet"]}, {**PLAIN, "respelt": {"words": "w"}})]
same("filing it makes a parked puzzle due again, as `respelt` does", len(set(hashes)), 3)

APP = """
import { S } from "./web/app/state.js";
import { alphabetKeys, squareChars, squareKey } from "./web/app/text.js";
import { slipNote } from "./web/app/entry.js";
const typed = (puzzle, keys) => { S.P = puzzle; return keys.map((k) => (squareKey(k) ? squareChars(k) : "")); };
const some = { alphabet: { some: "russian" }, entries: [] };
const every = Array.from({ length: 0x3000 }, (_, i) => String.fromCharCode(i));
const out = { russian: typed(some, [..."%s"]).join(""), small: typed(some, ["й", "с", "ё", "q", "1", "Tab"]), every: typed(some, every),
  keys: alphabetKeys().join(""), pasted: squareChars("Сарай"), note: [slipNote(some), slipNote({ entries: [] })] };
out.plain = typed({}, ["й", "С", "c"]); out.plainKeys = alphabetKeys();
console.log(JSON.stringify(out));
""" % RUSSIAN
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True, text=True).stdout)
same("the page holds each Russian letter as the checks do", app["russian"], held)
same("small letters, a Latin key, and no other", app["small"], ["Й", "C", "E", "Q", "", ""])
same("the page and the checks take the same characters", "".join(sorted(set("".join(app["every"])))), "".join(sorted("ABCDEFGHIJKLMNOPQRSTUVWXYZ" + OWN)))
same("a key under the grid for each letter an English keyboard lacks", app["keys"], OWN)
same("a pasted word", app["pasted"], "CAPAЙ")
same("a plain puzzle takes none and has no keys", (app["plain"], app["plainKeys"]), (["", "", "C"], []))
same("the page says where the keys are, here alone", ["under the grid" in n for n in app["note"]], [True, False])

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
