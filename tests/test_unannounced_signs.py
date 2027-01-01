#!/usr/bin/env python3
"""Squares with a sign for a whole word which only the printed solution shows (tools/unannounced_signs.py, Listener 2849): the mark on
the puzzle, what bears it out, and that without the mark such a page is refused as before."""
import copy
import json
import subprocess
import sys

import _path  # puts tools/ on sys.path
import hand_answers
import provenance
import puzzle_integrity
import puzzle_schema
import unannounced_signs as signs
from _check import got_want_below as same, fails

LEO = "\u264c"
NOTE = "The sign for Leo reads as either LION or LEO: Lionheart, Leotard, Hole out, Scallion"


def light(number, direction, x, y, solution, word):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(solution), "clue": {"text": "Some words"},
            "solution": solution, "alteration": {"from": word, "steps": [{"op": "symbol"}]}}


# One square read LION across and LEO down, and one that a single light meets.
PAGE = {"id": "listener-99999", "preamble": "Clues are normal.", "symbols": True, "dimensions": {"cols": 6, "rows": 7},
        signs.KEY: {"sign": LEO, "note": NOTE, "readers": 3},
        "entries": [light(1, "across", 0, 0, LEO + "HEART", "LIONHEART"), light(1, "down", 0, 0, LEO + "TARD", "LEOTARD"),
                    light(2, "across", 0, 6, "SCAL" + LEO, "SCALLION")]}


def changed(edit, page=PAGE):
    p = copy.deepcopy(page)
    edit(p)
    return signs.faults(p)


def mark(**more):
    return lambda p: p[signs.KEY].update(more)


def relight(k, **more):
    return lambda p: p["entries"][k].update(more)


same("a page that bears its mark out", signs.faults(PAGE), [])
same("the sign may read one way across and another down", [signs.reading(PAGE, w, s) for w, s in (
    ("LIONHEART", LEO + "HEART"), ("LEOTARD", LEO + "TARD"), ("LYNXHEART", LEO + "HEART"))], ["LION", "LEO", None])
same("a page without the mark has nothing to judge, and reads no sign", (signs.faults({"entries": []}), signs.reading({}, "LEO", LEO)), ([], None))
same("a word that is not listed", ["not in the word list" in w for w in changed(relight(1, solution=LEO + "TARQ", alteration={"from": "LEOTARQ"}))], [True])
same("a light that keeps no word as its `from`", len(changed(lambda p: p["entries"][1].pop("alteration"))), 1)
listed, signs.clash_symbols.lexicon = signs.clash_symbols.lexicon, lambda: {"LION", "LEO"}
same("a lone light two names fit", ["may be" in w for w in changed(
    lambda p: p.update(entries=[light(1, "across", 0, 0, LEO, "LION")]))], [True])
signs.clash_symbols.lexicon = listed
same("the print must say each reading used", ["do not say so" in w for w in changed(mark(note="The sign for Leo reads as LEO in this grid."))], [True, True])
same("fewer than three readings", len(changed(mark(readers=2))), 1)
same("a sign no square may hold", len(changed(mark(sign="\u2603"))), 1)
same("a mark no square needs", ["drop the mark" in w for w in changed(lambda p: p.update(entries=[
    {**light(1, "across", 0, 0, "HEART", "HEART"), "alteration": None}]))], [True])
same("a preamble that speaks of signs needs no mark", ["drop the mark" in w for w in changed(
    lambda p: p.update(preamble="Some answers are entered as symbols."))], [True])
same("a puzzle not solved yet is not judged", changed(lambda p: p["entries"][0].pop("solution")), [])
flags = []
puzzle_integrity.check_symbols({**PAGE, signs.KEY: {**PAGE[signs.KEY], "readers": 2}}, flags)
same("the integrity check asks", any(signs.KEY in why for _, _, why in flags), True)

same("a square typed `*` takes the sign its reader names", signs.typed(PAGE, ["A*"], [(1, 2, "zodiac sign for Leo")]), (["A" + LEO], None))
same("one he calls something else does not", signs.typed(PAGE, ["A*"], [(1, 2, "a fish")])[0], None)
same("nor one he does not list", signs.typed(PAGE, ["A*"], [])[0], None)
ROWS = {who: ["A" + LEO] for who in ("one", "two", "three")}
SAID = {"one": "", "two": NOTE + ".", "three": "Beside it: " + NOTE}
same("three alike, two with the words", signs.settled(PAGE, ROWS, SAID), None)
same("two readers are too few", signs.settled(PAGE, {"one": ["A"], "two": ["A"]}, SAID) is None, False)
same("three that differ in a square", signs.settled(PAGE, {**ROWS, "two": ["B" + LEO]}, SAID) is None, False)
same("words only one of them has", signs.settled(PAGE, ROWS, {**SAID, "two": ""}) is None, False)
same("a page with no mark is not asked", signs.settled({}, {}, {}), None)

item = {"solution": LEO + "HEART", "alteration": {"from": "LIONHEART", "steps": [{"op": "symbol"}]}}
OPEN = {**PAGE, "openGrid": {"way": "plain"}}
same("a word the print lists is the print's", provenance.on_grid(OPEN, item), True)
same("also where it prints two words", provenance.on_grid(OPEN, {"solution": "HO" + LEO + "UT", "alteration": {
    "from": "HOLEOUT", "steps": [{"op": "symbol"}]}}), True)
same("one it does not list is not", provenance.on_grid({**OPEN, signs.KEY: {**PAGE[signs.KEY], "note": "LION or LEO: Leotard"}}, item), False)
same("nor any on a page without the mark", provenance.on_grid({k: v for k, v in OPEN.items() if k != signs.KEY}, item), False)
same("nor one altered some other way too", provenance.on_grid(OPEN, {**item, "alteration": {
    "from": "LIONHEART", "steps": [{"op": "symbol"}, {"op": "reversal"}]}}), False)

same("the schema has the key", [p for p in puzzle_schema.validate(puzzle_schema.order(PAGE)) if signs.KEY in p], [])
same("and wants three readers", bool([p for p in puzzle_schema.validate({**PAGE, signs.KEY: {**PAGE[signs.KEY], "readers": 2}})
                                      if signs.KEY in p]), True)
GRID = {"grid": ["A*"], "multi": [[1, 2, "LEO"]]}
same("the filer takes the sign on a marked page", hand_answers.typed_squares(PAGE, GRID), (["A" + LEO], None))
same("and refuses it on any other", "the preamble is not read to say so" in hand_answers.typed_squares({"preamble": "Clues are normal."}, GRID)[1],
     True)

APP = """
import { S } from "./web/app/state.js";
import { alphabetKeys, signHTML, squareChars, squareKey } from "./web/app/text.js";
S.P = { symbols: true, entries: [] };
const out = { plain: [alphabetKeys(), signHTML()] };
S.P = { symbols: true, unannouncedSigns: { sign: "%s", note: "a <b> note" }, entries: [] };
Object.assign(out, { keys: alphabetKeys(), taken: squareKey("%s") && squareChars("%s"), said: signHTML() });
console.log(JSON.stringify(out));
""" % (LEO, LEO, LEO)
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True, text=True).stdout)
same("other puzzles have no such key or words", app["plain"], [[], ""])
same("the sign is one key of several", (LEO in app["keys"], len(app["keys"]) > 3, app["taken"]), (True, True, LEO))
same("the finished page quotes the print", (LEO in app["said"], "a &lt;b&gt; note" in app["said"]), (True, True))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
