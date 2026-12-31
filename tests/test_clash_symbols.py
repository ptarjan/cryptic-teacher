#!/usr/bin/env python3
# Squares printed with a sign for the word their two clashing answers make there (tools/clash_symbols.py, tools/hand_answers.py --grids:
# Listener 3300, whose crossed swords are battles).
#
#     python3 tests/test_clash_symbols.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import clash_symbols as C
import hand_answers as H
import puzzle_paths
import trove_solution_ocr
from _check import indented as check, fails

trove_solution_ocr.corpus_words = lambda: frozenset()   # the fast tier's checkout has no corpus to read them from

page = json.loads(puzzle_paths.find("listener-3300").read_text(encoding="utf-8"))
for held in page["entries"] + page["unclued"]:
    held.pop("solution", None), held.pop("split", None), held.pop("annotation", None)
page.pop("fullSquares", None)
page.update(solutions={"origin": "unsolved"}, preambleGrants=[{"grants": ["fullSquares"], "words":
            "Clashes will be found in some squares and are to be resolved _symbolically_ within the squares themselves."}])
ROWS = ("WHITEARMCHUMF AAAHABELIADOM SEGOLEVEQUIHI TMORGLAYALDAS ETNAAOMASSAIL RHEAIMPAIR*R* GOSHTEBRANL*E LEICORPUSW*T* "
        "ARMLETRML*NER SIITYDIS*LUEC SAURYIM*DERTH YCMIAS*RATEUE KHUMPDAMASKIN").split()
NOTE = ("The following battles appeared in the grid: IVRY 1590 MARNE 1914/18 ACCRA 1824 ALMA 1854 LAON 1814 AGINCOURT 1415 VARESE 1859 "
        "PARMA 1734 ULM 1805 entered as symbolically crossed swords.")
SOLVED = {"37-across": "WALTON", "45-down": "RESEDA", "48-across": "IMPAR", "10-down": "ALG"}


def filed(rows=ROWS, notes=(NOTE, NOTE, ""), solved=SOLVED, of=page):
    """(the file as written, what refused it) of the page from three readers."""
    got, write, find = {}, H.write_puzzle_file, H.puzzle_paths.find
    with tempfile.TemporaryDirectory() as folder:
        for k, note in enumerate(notes):
            place = Path(folder, "grids", f"reader{k}", "3300.json")
            place.parent.mkdir(parents=True)
            place.write_text(json.dumps({"grids": [{"number": 3300, "caption": "Solution to No 3300", "grid": rows, "note": note}]}))
        bars, held = Path(folder, "3300.json"), Path(folder, "listener-3300.json")
        bars.write_text(json.dumps({"bars": of["bars"]}))
        held.write_text(json.dumps(of))
        H.write_puzzle_file, H.puzzle_paths.find = lambda path, puzzle: got.update(puzzle), lambda pid: held
        try:
            out = H.apply_grids(Path(folder, "grids"), [("listener-3300", "1995-04-29", "https://example.org/x")], write=True, bars=folder,
                                altered={"3300": {lid: {"from": word, "steps": []} for lid, word in solved.items()}})
        finally:
            H.write_puzzle_file, H.puzzle_paths.find = write, find
    return got, "; ".join(why for _, why in out["refused"])


check("the preamble says the clashes are signs", C.stated(page))
check("and no other page does", not C.stated({**page, "preamble": "Clashes will be found in some squares."}))
done, why = filed()
check("the page is filed", why == "")
answers = {H.entry_id(e): (e["solution"], e.get("split")) for e in done.get("entries", ())}
check("a sign's word is cut between its two answers", (answers["27-across"], answers["13-down"]) == (("MARRY", "MA/R/RY"), ("MISLIVE", "M/I/S/L/IV/E")))
check("one letter of it is no cut", answers["50-across"] == ("MIASM", None))
check("each square holds the whole word", {(s["x"], s["y"]): s["holds"] for s in done["fullSquares"]} == {
    (12, 5): "IVRY", (10, 5): "MARNE", (11, 6): "ACCRA", (10, 7): "ALMA", (12, 7): "LAON", (9, 8): "AGINCOURT", (8, 9): "VARESE",
    (7, 10): "PARMA", (6, 11): "ULM"})
check("the filed page has no fault", C.faults(done) == [])

check("a note one reader alone typed is none", "a note of 0 words" in filed(notes=(NOTE, "", ""))[1])
check("nor is a list a word short", "a note of 8 words" in filed(notes=(NOTE.replace("ULM 1805 ", ""),) * 3)[1])
check("an answer in no word list is refused until a person solves its clue",
      "48-across IMPAR" in filed(solved={k: v for k, v in SOLVED.items() if k != "48-across"})[1])
check("and one solved otherwise is", "48-across IMPAR" in filed(solved={**SOLVED, "48-across": "IMMAR"})[1])
check("a printed word one letter off another stands only on its solved clue",
      "10-down ALG" in filed(solved={k: v for k, v in SOLVED.items() if k != "10-down"})[1])
check("a wrong list fits nowhere", "no way to put" in filed(notes=(NOTE.replace("AGINCOURT", "TRAFALGAR"),) * 3)[1])
uncounted = copy.deepcopy(page)
for e in uncounted["entries"]:
    e["clue"].pop("enumeration", None)
check("answers without counts are not tried", "have no count to hold them to" in filed(of=uncounted)[1])

wrong = copy.deepcopy(done)
next(s for s in wrong["fullSquares"] if s["holds"] == "ULM")["holds"] = "LUM"
check("a square that holds another word is a fault", any("(6, 11) holds LUM" in why for why in C.faults(wrong)))
wrong["fullSquares"] = []
check("and so is a page with no clash listed", C.faults(wrong) == ["the preamble has answers clash in some squares, and none is listed"])

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
