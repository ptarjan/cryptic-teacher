#!/usr/bin/env python3
"""A Listener whose preamble says every entry is a number is filed `numeric` (source_rows.numbers_stated), and one whose
clues lead to words keeps their lengths, which are not its lights' (source_rows.words_counted)."""
import copy
import json
import re
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import plain as check, fails

import apply_solution
import page_html
import puzzle_integrity
import puzzle_paths
import puzzle_write
import source_rows

ROOT = Path(__file__).resolve().parent.parent

YES = ["Every number entered in the grid is a prime number below 500. Clues lead to two words of the indicated length.",
       "Each grid entry consists of two numbers, the second a multiple of the first.",
       "All entries are perfect squares, and no two are the same.",
       "Every light is a three-digit number.",
       "The answers are numbers of from one to five digits, and appear in straight lines.",
       "Each clue gives the factors in order. No entry begins with a zero.",
       "No grid entry starts with a zero.",
       "Each clue is of a row. No light commences with zero.",
       "All grid entries are different; none starts with a zero.",
       "These statements about the numbers 1 to 30 are also true of their respective lights.",
       "Clue answers are to be encoded before entry using a permutation of the digits 0 to 9. No clue answer or grid entry starts with "
       "a zero. A clue that names another means the encoded version of its answer.",
       "Recurring decimals must be converted to integers before use, and no grid entry begins with a zero.",
       "Primes are allocated to letters. The clues are dates (except 10 across which is a figure of another kind), and no light may start with a zero.",
       "Note:\u2014Numbers written thus: 7A.12D are to be read as one number. A=Across. D=Down."]
NO = {"answers named together": "Lights written thus: 7A.12D are to be read as one phrase.",
      "only mentions numbers": "Numbers in brackets give the length of each entry. Every clue has a misprint.",
      "a length, not a number": "Each entry is a number of letters shorter than its answer.",
      "a few digits": "Two squares hold digits, which the title explains.",
      "some entries": "Some entries are numbers. No entry begins with a zero.",
      "numerical entries beside words": "The six numerical entries are primes. No entry begins with a zero.",
      "all but one": "Every entry is a number except 1 across.",
      "not every": "Not every entry is a number.",
      "words coded into digits": "Each letter of an answer is to be encoded as a single digit before entry. No light begins with a zero.",
      "words coded, beside a permutation": "Letters are encoded as digits. A permutation of the digits is the key. No entry begins with a zero.",
      "answers converted": "Answers must be converted to integers by their letters. No entry begins with a zero.",
      "a letter's alphabet number": "Each letter is entered as its number, A=1 to Z=26. No entry begins with zero.",
      "numbers in letters": "All entries are numbers, in hexadecimal.",
      "numbers spelt": "Every entry is a number spelt out in French.",
      "words with a dictionary": "All entries are numbers of a kind. Chambers Dictionary is recommended.",
      "numbers in the clues": "Every number in the clues is a prime number.",
      "a letter for each number": "Each letter stands for a different number.",
      "no preamble": ""}


def light(solution=None, enumeration="7"):
    e = {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3,
         "clue": {"text": "Criticism of a play on words", "enumeration": enumeration}}
    return {**e, "solution": solution} if solution else e


def puzzle(preamble, pid="listener-99999", solution=None, **extra):
    return {"id": pid, "preamble": preamble, "entries": [light(solution)], **extra}


def numeric_flags(p):
    out = []
    puzzle_integrity.check_numeric(p, out)
    return out


for said in YES:
    check(f"a numerical: {said}", source_rows.numbers_stated(puzzle(said)))
    check(f"refused without the flag: {said}", len(numeric_flags(puzzle(said))) == 1)
    check(f"passed with it: {said}", not numeric_flags(puzzle(said, numeric=True)))
for why, said in NO.items():
    check(f"not a numerical ({why})", not source_rows.numbers_stated(puzzle(said)) and not numeric_flags(puzzle(said)))
for key, value in (("digits", True), ("symbols", True), ("alphabet", "greek"), ("lettersAsNumbers", {"in": "roman", "words": "x"})):
    check(f"nor one that files {key}", not source_rows.numbers_stated(puzzle(YES[5], **{key: value})))
check("nor one with a filed answer in letters", not source_rows.numbers_stated(puzzle(YES[5], solution="CAT")))
check("another series is not asked", not numeric_flags(puzzle(YES[5], pid="azed-99999")))

# The writer sets it, once the preamble is on the puzzle.
fixture = json.loads((ROOT / "tools" / "fixtures" / "cryptic-24104.json").read_text(encoding="utf-8"))
real = puzzle_integrity.refuse_bad_write
puzzle_integrity.refuse_bad_write = lambda puzzle, old=None: None    # (the fixture is a Guardian in all but its id)
try:
    with tempfile.TemporaryDirectory() as tmp:
        puzzle_paths.PUZZLE_DIR = Path(tmp) / "puzzles"

        def written(preamble, pid="listener-99999", first=None):
            p = {**copy.deepcopy(fixture), "id": pid, "number": int(pid.split("-")[1]), "preamble": preamble}
            p["entries"] = [{k: v for k, v in e.items() if k not in ("solution", "annotation")} for e in p["entries"]]
            p["solutions"] = {"origin": "unsolved"}
            if first:
                p["entries"][0]["clue"] = {**p["entries"][0]["clue"], "text": first}
            if pid.startswith("listener"):
                p["source"] = {"publisher": "Listener", "url": "https://go.gale.com/ps/retrieve.do", "retrievedFrom": "newspaper",
                               "acquiredBy": "tools/file_gale_listener.py", "acquiredOn": "2026-12-29", "gridOrigin": "published"}
            return puzzle_write.prepared(Path(tmp) / f"{pid}.json", p)

        check("the writer files the flag from the preamble", written(YES[0]).get("numeric") is True)
        check("and none on a doubtful one", "numeric" not in written(NO["words coded into digits"]))
        check("nor in another series", "numeric" not in written(YES[0], "cryptic-24104"))
        # The signs are spelt after the flag is set, in the same write, so no puzzle is filed marked with a dash for a minus.
        check("the write that marks a number puzzle stores its minus",
              written(YES[0], first="Cube \u2014 D")["entries"][0]["clue"]["text"] == "Cube \u2212 D")
finally:
    puzzle_integrity.refuse_bad_write = real


# The counts are the clued words': passed over in such a numerical, and held to the light in every other puzzle.
def length_flags(p):
    out = []
    puzzle_integrity.check_length(p, p["entries"], out)
    return out


check("a word's count is not held to a light of figures", not length_flags(puzzle(YES[0], solution="137", numeric=True)))
check("the light's own length still is", len(length_flags(puzzle(YES[0], solution="13", numeric=True))) == 1)
check("a numerical that says nothing of words is held to its counts",
      len(length_flags(puzzle(YES[5], solution="137", numeric=True))) == 1)
check("and so is a puzzle of words", len(length_flags(puzzle(YES[0], solution="CAT"))) == 1)

# The page says whose count it is.
clue = light()["clue"]
check("the page names the words", page_html.clue_html_text(clue, True).endswith(" (clued words: 7)"))
check("and prints any other count alone", page_html.clue_html_text(clue).endswith(" (7)"))
js = re.search(r"const WORDS_COUNTED = /(.+)/i;", (ROOT / "web" / "app" / "marks.js").read_text(encoding="utf-8"))
check("the app asks the same words of the preamble", js and js[1] == source_rows.WORDS_COUNTED.pattern)

# A complete fill of bare figures shows a numerical that neither its clues nor its preamble do (Listeners 1023, 2499).
def box(number, direction, x, y):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": 3, "clue": {"text": "a + b"}}


BOXES = {"id": "listener-99999", "series": "listener", "dimensions": {"cols": 3, "rows": 5},
         "entries": [box(1, "across", 0, 0), box(4, "across", 0, 1), box(5, "across", 0, 2), box(6, "across", 0, 3), box(7, "across", 0, 4),
                     box(1, "down", 0, 0), box(2, "down", 1, 0), box(3, "down", 2, 0)]}
FIGURES = {"1-across": "137", "4-across": "246", "5-across": "815", "6-across": "999", "7-across": "100",
           "1-down": "128", "2-down": "341", "3-down": "765"}
shown = apply_solution.figures_throughout
check("figures in every light make a numerical", shown(BOXES, FIGURES))
check("one word does not", not shown(BOXES, {**FIGURES, "6-across": "CAT"}))
check("nor a light left open", not shown(BOXES, {k: v for k, v in FIGURES.items() if k != "6-across"}))
check("nor figures made from a word", not shown(BOXES, FIGURES, {"6-across": "NINE"}))
check("nor a letter's number", not shown({**BOXES, "letterValue": {"in": "order"}}, FIGURES))
check("nor a crossing that disagrees", not shown(BOXES, {**FIGURES, "1-down": "928"}))
check("nor a number too short", not shown(BOXES, {**FIGURES, "6-across": "99"}))
check("nor another series", not shown({**BOXES, "id": "times-99999", "series": "times"}, FIGURES))
sys.exit(1 if fails else 0)
