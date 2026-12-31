#!/usr/bin/env python3
# A magic square whose numbers say which square of a second grid holds each clue's answer (tools/numbered_places.py,
# tools/hand_answers.py --grids: Listener 3179).
#
#     python3 tests/test_numbered_places.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import hand_answers as H
import numbered_places as N
import provenance
import puzzle_integrity
import puzzle_paths
from _check import indented as check, fails

page = json.loads(puzzle_paths.find("listener-3179").read_text(encoding="utf-8"))
for held in page["entries"] + page["offGrid"]:
    held.pop("solution", None), held.pop("split", None)
page.pop("fullSquares", None)
page.update(digits=True, solutions={"origin": "unsolved"}, preambleGrants=[
    {"grants": ["fullSquares"], "words": "Numbers, not letters, are to be entered in grid I"}])
# Not the printed solution: a magic square of the same kind made by steps of (1, 2), and made-up words
ONE = [[(x + 2 * y) % 5 * 5 + (x + 3 * y) % 5 + 1 for x in range(5)] for y in range(5)]
WORDS = [["ABCDE"[y] + "AEIOU"[x] + "T" for x in range(5)] for y in range(5)]
NOTE = "The solution to Grid I gave the location of each answer (all three-letter words) in Grid II to form longer words."


def typed(one=ONE, words=WORDS):
    """The page as a reader types it."""
    rows, multi = [], []
    for y, row in enumerate([[str(n) for n in r] for r in one] + [["#"] * 5] + words, 1):
        rows.append("".join(c if len(c) == 1 else "*" for c in row))
        multi += [[y, x, c] for x, c in enumerate(row, 1) if len(c) > 1]
    return {"number": "3179", "caption": "SOLUTIONS CROSSWORD NO 3179", "grid": rows, "multi": multi}


def filed(one=ONE, words=WORDS, notes=(NOTE, NOTE.upper(), ""), of=page):
    """(the file as written, what refused it) of the page from three readers."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "listener-3179.json"
        path.write_text(json.dumps(of), encoding="utf-8")
        for reader, note in zip("abc", notes):
            (Path(folder) / reader).mkdir()
            (Path(folder) / reader / "3179.json").write_text(json.dumps({"grids": [{**typed(one, words), "note": note}]}))
        thick = Path(folder) / "print" / "bars"    # a barred grid is answered only with the bars read off its print
        thick.mkdir(parents=True)
        (thick / "3179.json").write_text(json.dumps({"bars": of["bars"]}))
        find, wrote = puzzle_paths.find, {}
        write, H.write_puzzle_file = H.write_puzzle_file, lambda _, puzzle: wrote.update(puzzle)
        puzzle_paths.find = lambda _: path
        try:
            out = H.apply_grids(folder, [("listener-3179", "1992-12-26", "https://example.org/solution")], write=True, bars=thick)
        finally:
            puzzle_paths.find, H.write_puzzle_file = find, write
        return wrote, "".join(why for _, why in out["refused"])


flat = [n for row in ONE for n in row]
check("the numbers have letters, Q left out", (N.code(page["preamble"])[16], N.code(page["preamble"])[17], N.code(page["preamble"])[25]) == ("P", "R", "Z"))
check("a code that leaves out another number of letters is none", N.code("A = 1, B = 2, ...Z = 24 (Q being absent)") == {})
check("a magic square is one", N.magic_fault(flat, True) is None)
swapped = [flat[1], flat[0], *flat[2:]]
check("two squares changed about are none", "column 1 adds up to" in N.magic_fault(swapped, False))
check("nor a number twice", "each once" in N.magic_fault([flat[1], *flat[1:]], False))
plain = [17, 24, 1, 8, 15, 23, 5, 7, 14, 16, 4, 6, 13, 20, 22, 10, 12, 19, 21, 3, 11, 18, 25, 2, 9]
check("broken diagonals count only where they are said to", N.magic_fault(plain, False) is None and N.magic_fault(plain, True))

solved, why = filed(notes=(NOTE, NOTE, ""))
check("the page is filed", why == "")
said = {item["label"]: item["solution"] for item in solved["offGrid"]}
check("a clue has the word where grid I holds its number", all(
    said[str(ONE[y][x])] == WORDS[y][x] for y in range(5) for x in range(5)))
letters = N.code(page["preamble"])
check("and a clue of grid I its numbers' letters", said["b"] == "".join(letters[n] for n in ONE[0][2:]))
check("the note is kept", solved["solutions"]["placed"]["words"] in NOTE)
check("the written page has no fault", N.faults(solved) == [])
check("one note alone is not enough", "no two readers" in filed(notes=(NOTE, "", ""))[1])
check("nor no note", "no two readers" in filed(notes=("", "", ""))[1])
check("a square misread alike by all is refused", "grid I" in filed(one=[[ONE[0][1], ONE[0][0], *ONE[0][2:]], *ONE[1:]])[1])
check("so is a word of another length", "three letters in every square" in filed(words=[["HA", *WORDS[0][1:]], *WORDS[1:]], notes=(NOTE, NOTE, ""))[1])
check("and a clue number missing", "not numbered 1 to 25" in filed(notes=(NOTE, NOTE, ""), of={**page, "offGrid": page["offGrid"][:-1] + [
    {**page["offGrid"][-1], "label": "26"}]})[1])

wrong = copy.deepcopy(solved)
wrong["offGrid"][5]["solution"] = "ZZZ"
check("another answer is a fault", "ZZZ" in "".join(N.faults(wrong)))
check("the note on a page of no magic square is one", N.faults({**solved, "preamble": "Two grids."}) != [])
check("and on answers no paper printed", any("solutions.placed" in f for f in provenance.check(
    {**solved, "solutions": {**solved["solutions"], "origin": "model"}})))
bare = {**solved, "solutions": {"origin": "model"}}
check("a page solved without it is held to the sums alone", N.faults(bare) == [])
check("any other page is left alone", N.answers({**page, "digits": False}, {}, None) == ({}, None) and N.stated({**page, "numberedParts": []}) is None)
held = {(x, y): str(n) for y, row in enumerate(ONE) for x, n in enumerate(row)} | {(0, 6): "ABT"}
check("grid I's numbers read as letters where a clue's squares are", N.lettered(page, held)[0, 0] == letters[ONE[0][0]])
check("grid II's words as they are", N.lettered(page, held)[0, 6] == "ABT")
check("no other page's do", N.lettered({**page, "digits": False}, held) == held)
clean = puzzle_integrity.loose_faults(solved)
check("the lines of a filed page have no fault", clean == [])
check("without the note no light names them", "no light names this line" in "".join(puzzle_integrity.loose_faults(bare)))
print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
