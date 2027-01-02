#!/usr/bin/env python3
# Answers a person read by eye (tools/hand_answers.py) are marked solutions.hand, and no reread
# changes or drops them.
#
#     python3 tests/test_hand_answers.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import contextlib
import copy
import hashlib
import json
import re
import tempfile
from pathlib import Path
from unittest import mock
import _path  # puts tools/ on sys.path
import apply_solution
import disputed_square
import file_archive_org_puzzles as archive
import hand_answers as H
import proved_squares
import provenance
import source_rows
import trove_solution_ocr
from _check import indented as check, fails


def entry(number, direction, x, y, word, solution):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(word),
            "clue": {"text": f"clue {number}", "enumeration": str(len(word))}, "solution": solution}


def puzzle():
    # 1A CAT across at (0,0); 1D COW down from (0,0); 2D TEA down from (2,0).
    return {"id": "times-1", "number": 1, "date": "2000-01-01", "dimensions": {"cols": 3, "rows": 3},
            "source": {"publisher": "Times", "retrievedFrom": "newspaper", "acquiredBy": archive.TOOL,
                       "acquiredOn": "2026-01-01", "gridOrigin": "published",
                       "url": "https://archive.org/details/times-1"},
            "solutions": {"origin": "published"},
            "entries": [entry(1, "across", 0, 0, "CAT", "CAT"), entry(1, "down", 0, 0, "COW", "COW"),
                        entry(2, "down", 2, 0, "TEA", None)]}


rows = H.parse("# note\ntimes-1 2d tea\ntimes-1 1 across CAT\n")
check("parse reads lines", rows == [("times-1", 2, "down", "TEA"), ("times-1", 1, "across", "CAT")])
try:
    H.parse("times-1 nonsense")
    check("parse refuses a bad line", False)
except ValueError:
    check("parse refuses a bad line", True)

# A light with no clue: its letters are held to every light that crosses it.
across = lambda y: [{"x": x, "y": y} for x in range(3)]
bare = {**puzzle(), "unclued": [{"cells": across(2)}, {"cells": [{"x": 2, "y": y} for y in range(3)]}]}
loose_light = lambda n, word, p=bare, **kw: H.fill(copy.deepcopy(p), n, "unclued", word, **kw)
check("parse reads an unclued light", H.parse("times-1 2-unclued Tea") == [("times-1", 2, "unclued", "TEA")])
check("an unclued light takes the letters its crossings hold", loose_light(1, "WAG") is None)
check("and no others", "a crossing holds W (letter 1)" in loose_light(1, "BAG"))
check("nor another length, nor a light that is not there", "is 3 long" in loose_light(1, "WAGE") and "no unclued light 3" in loose_light(3, "WAG"))
both = copy.deepcopy(bare)
check("two go in, and agree with each other", H.fill(both, 1, "unclued", "WAG") is None and [u.get("solution") for u in both["unclued"]] == ["WAG", None]
      and "holds G" in loose_light(2, "TEA", both) and H.fill(both, 2, "unclued", "TAG") is None and "hand" not in both["solutions"])
check("a held one is replaced only when asked", "already holds WAG" in loose_light(1, "WIG", {**both, "unclued": both["unclued"][:1]})
      and loose_light(1, "WIG", {**both, "unclued": both["unclued"][:1]}, replace=True) is None)
check("two lines that disagree at a square clash", "puts" in (H.clashing(bare, [("times-1", 1, "unclued", "WAG"), ("times-1", 2, "down", "TEA")]) or ""))

# A clue answered in no light: the word the paper prints for it is held to the count alone.
check("parse reads an off-grid line and a hyphened light", H.parse("times-1 2-offgrid Pest\ntimes-1 2-down TEA")
      == [("times-1", 2, "offgrid", "PEST"), ("times-1", 2, "down", "TEA")])
loose = {**puzzle(), "solutions": {"origin": "unsolved"},
         "offGrid": [{"label": "1, 2", "clue": {"text": "pet", "enumeration": "3"}}, {"label": "3", "clue": {"text": "drink"}}]}
off = lambda n, word, p=loose, **kw: H.fill(p, n, "offgrid", word, today="2026-11-06", **kw)
check("an off-grid answer its clue counts otherwise is refused", "counts 3" in off(1, "GOAT"))
check("so is one whose clue has no count", "prints no count" in off(2, "GOAT"))
four = {**copy.deepcopy(loose), "preamble": "All the words are four-lettered, and each has all but one of its letters in common with the next."}
check("unless the preamble gives every word its length", off(2, "MILK", four) is None and four["offGrid"][1]["solution"] == "MILK"
      and four["solutions"] == {"origin": "published", "hand": {"2-offgrid": "2026-11-06"}})
check("which the word must have", "counts 4" in off(2, "WATER", {**copy.deepcopy(loose), "preamble": four["preamble"]}))
check("the clue's own count comes first", "counts 3" in off(1, "GOAT", four))
for said, length in (("All answers are nine letters long; those to down clues must be jumbled.", 9), ("All of the words are of 5 letters.", 5),
                     ("All the across words are four-lettered.", None), ("All the words are three- or four-lettered.", None),
                     ("All the words are four-lettered except the last.", None), ("All the words are four-lettered, but for the first.", None), ("All words are in Chambers. Four-letter words are clued.", None),
                     ("All the words are four-lettered. All answers are six letters long.", None), (None, None)):
    check(f"a stated length: {said}", H.stated_length(said) == length)
# A word ladder's rungs off the grid: as long as the others, and held by their neighbours
ladder = {**puzzle(), "alphabet": "greek", "looseClues": True, "preamble": "Each rung has two of its letters in common with the next.",
          "offGrid": [{"clue": {"text": "(1) 1a"}, "noAnswer": True}, {"clue": {"text": "b"}, "solution": "ΝΑΟ"}, {"clue": {"text": "c"}, "solution": "ΝΟΥ"}],
          "solutions": {"origin": "published", "workedOut": {"2-offgrid": "m", "3-offgrid": "m"}}}
ladder["entries"] = [{**entry(1, "across", 0, 0, "ΝΑΙ", "ΝΑΙ"), "clue": {"lines": [1]}}]
check("a ladder's rungs in order, a light's with the rest", H.rungs(ladder) == ["ΝΑΙ", "ΝΑΟ", "ΝΟΥ"] and H.rung_fault(ladder) is None)
check("a Greek answer is parsed", H.parse("listener-664 2-offgrid ναυ") == [("listener-664", 2, "offgrid", "ΝΑΥ")])
check("a rung read in print goes in by the others' length, no longer worked out", H.fill(ladder, 2, "offgrid", "ΝΑΥ", True, "2026-11-06") is None
      and ladder["solutions"] == {"origin": "published", "workedOut": {"3-offgrid": "m"}, "hand": {"2-offgrid": "2026-11-06"}} and not H.rung_fault(ladder))
check("one of another length does not", "counts 3" in H.fill(ladder, 3, "offgrid", "ΝΑΥΣ", True))
check("the same told backwards, and the notes under it are no rungs", H.rungs({**ladder, "preamble": "Each ‘rung’ having two letters in common with its predecessor.",
      "offGrid": [*ladder["offGrid"], {"heading": "NOTES", "label": "2", "clue": {"text": "d"}, "noAnswer": True}]}) == H.rungs(ladder) != [])
check("but a note's heading is what says so", H.rungs({**ladder, "offGrid": [*ladder["offGrid"], {"label": "2", "clue": {"text": "d"}, "noAnswer": True}]}) == [])
check("nor one in our letters", "not in the letters" in H.fill(ladder, 3, "offgrid", "NAO", True))
check("nor a Greek one in a plain puzzle", "not in the letters" in off(1, "ΝΑΟ"))
check("a rung its neighbour does not hold is a fault", H.fill(ladder, 3, "offgrid", "ΠΑΣ", True) is None
      and H.rung_fault(ladder) == "rungs 2 and 3, ΝΑΥ and ΠΑΣ, do not have just 2 letters in common" and "workedOut" not in ladder["solutions"])
check("no other page is a ladder", H.rungs({**ladder, "preamble": "Each rung is a word."}) == [] and H.rung_fault(loose) is None)
check("and one of no line the puzzle has", "no clue line 3-offgrid" in off(3, "GOAT"))
check("a write-up files none", "write-up" in off(1, "DOG", blog="x"))
check("nor does a run over a model's solve", "model" in off(1, "DOG", {**loose, "solutions": {"origin": "model", "model": "m"}}))
lit = copy.deepcopy(loose)
lit["entries"][0]["clue"] = {"lines": [1]}
check("nor for a line a light answers", "answered by the light" in off(1, "CAT", lit))
check("a refusal writes nothing", loose["solutions"] == {"origin": "unsolved"} and "solution" not in loose["offGrid"][0])
check("one its clue counts goes in, the print's", off(1, "DOG") is None and loose["offGrid"][0]["solution"] == "DOG"
      and loose["solutions"] == {"origin": "published", "hand": {"1-offgrid": "2026-11-06"}})
check("a line whose word may have a light is not marked as having none", "notEntered" not in loose["offGrid"][0])
sense = copy.deepcopy({**loose, "preamble": "At the first a synonym, at the second an antonym, of the word must be entered."})
check("one whose light holds its synonym is", off(1, "DOG", sense) is None and sense["offGrid"][0]["notEntered"] is True)
check("a held one is not replaced", "already holds DOG" in off(1, "CAT"))
check("provenance takes the mark", not any("solutions.hand" in f for f in provenance.check(loose)))
check("but not on a line without an answer", any("solutions.hand" in f for f in provenance.check(
    {**loose, "solutions": {"origin": "published", "hand": {"2-offgrid": "2026-11-06"}}})))
noted = {**copy.deepcopy(loose), "solutions": {"origin": "published", "notes": ["1. Dog (hidden)."]}}
check("the printed notes stand on a published key", not any("solutions.notes" in f for f in provenance.check(noted)))
check("and on no other", any("solutions.notes" in f for f in provenance.check({**noted, "solutions": {"origin": "model", "model": "m", "notes": ["x"]}})))
check("a line given twice is refused", "given twice" in H.clashing(loose, H.parse("times-1 1-offgrid DOG\ntimes-1 1-offgrid CAT")))

p = puzzle()
check("a wrong length is refused", "long" in (H.fill(p, 2, "down", "TE", today="2026-11-06") or ""))
check("a crossing clash is refused", "crossing" in (H.fill(p, 2, "down", "SEA", today="2026-11-06") or ""))
check("nothing written by a refusal", "hand" not in p["solutions"] and p["entries"][2]["solution"] is None)
check("a fit is taken", H.fill(p, 2, "down", "TEA", today="2026-11-06") is None)
check("the light is filled and marked", p["entries"][2]["solution"] == "TEA"
      and p["solutions"]["hand"] == {"2-down": "2026-11-06"})
check("a held answer is not replaced", "already holds" in (H.fill(p, 1, "across", "CUT", today="2026-11-06") or ""))
noted = copy.deepcopy(p)
noted["entries"][0]["annotationWithheld"] = {"why": "no wordplay for CAT", "clue": "clue 1"}
check("the same answer keeps its withheld note", H.fill(noted, 1, "across", "CAT", replace=True, today="2026-11-06") is None
      and "annotationWithheld" in noted["entries"][0])
check("a replaced answer drops the note argued against the old one",
      H.fill(noted, 1, "across", "COT", replace=True, today="2026-11-06") is None
      and "annotationWithheld" not in noted["entries"][0])
check("provenance passes", not [f for f in provenance.check(p) if "hand" in f])

bad = copy.deepcopy(p)
bad["solutions"]["hand"]["9-down"] = "2026-11-06"
check("provenance refuses a hand light the file lacks", any("solutions.hand" in f for f in provenance.check(bad)))

# A reread that reads another answer, or none, leaves the hand light as it is.
reading = copy.deepcopy(p)
reading["entries"][2]["solution"] = "TOO"
held = copy.deepcopy(p)
archive.merge_answers(held, reading, reread=True)
check("a reread does not change a hand light", held["entries"][2]["solution"] == "TEA")
reading["entries"][2]["solution"] = None
archive.merge_answers(held, reading, reread=True, drop={"2-down"})
check("a reread does not drop a hand light", held["entries"][2]["solution"] == "TEA")

# Nor does it change or drop a source_answer_wrong row's corrected word.
import source_rows
held = copy.deepcopy(p)
del held["solutions"]["hand"]
source_rows.SOURCE_ANSWER_WRONG[(held["id"], "2-down")] = ("TIN", "TEA", "test")
reading = copy.deepcopy(held)
reading["entries"][2]["solution"] = "TOO"
archive.merge_answers(held, reading, reread=True)
check("a reread does not change a corrected answer", held["entries"][2]["solution"] == "TEA")
reading["entries"][2]["solution"] = None
archive.merge_answers(held, reading, reread=True, drop={"2-down"})
check("a reread does not drop a corrected answer", held["entries"][2]["solution"] == "TEA")
del source_rows.SOURCE_ANSWER_WRONG[(held["id"], "2-down")]

# A reading's answer that crosses a hand letter on another is not taken.
other = puzzle()
other["entries"][0]["solution"] = None
H.fill(other, 2, "down", "TEA", today="2026-11-06")
reading = puzzle()
reading["entries"][0]["solution"] = "CUR"
archive.merge_answers(other, reading)
check("a reading crossing a hand letter is not taken", other["entries"][0]["solution"] is None)

# The mark survives every write (provenance.stamp), whatever the solution origin.
for origin, detail in (("published", {}), ("writeup", {"blog": "fifteensquared", "url": "https://x.test/a",
                                                          "date": "2026-01-01", "check": "x"})):
    marked = puzzle()
    marked["solutions"] = {"origin": origin, **detail}
    H.fill(marked, 2, "down", "TEA", today="2026-11-06")
    stamped = provenance.stamp(copy.deepcopy(marked), archive.TOOL)
    check(f"stamp keeps solutions.hand on a {origin} file", stamped["solutions"].get("hand") == {"2-down": "2026-11-06"})
    check(f"a second stamp leaves it too ({origin})", provenance.stamp(copy.deepcopy(stamped), archive.TOOL)["solutions"].get("hand")
          == {"2-down": "2026-11-06"})
unmarked = provenance.stamp(puzzle(), archive.TOOL)
check("an unmarked file gains no hand key", "hand" not in unmarked["solutions"])

# A light entered altered by the puzzle's rule (azed-1882 1D NICAC from NICAD, genius-45) is not
# "corrected" to its pre-alteration answer, alone or as a crossing pair in one run.
altered = puzzle()
altered["entries"][2]["solution"] = "TEA"
altered["entries"][0]["alteration"] = {"from": "CAD", "steps": [{"op": "substitution"}]}
altered["entries"][2]["alteration"] = {"from": "DEA", "steps": [{"op": "substitution"}]}
pair = {(1, "across"), (2, "down")}
why = H.fill(altered, 1, "across", "CAD", replace=True, today="2026-11-06", together=pair) or ""
check("an altered light is not given its pre-alteration answer", "altered" in why)
check("nothing of a refused altered light is written", altered["entries"][0]["solution"] == "CAT"
      and "hand" not in altered["solutions"])
why = H.fill(altered, 2, "down", "DEA", replace=True, today="2026-11-06", together=pair) or ""
check("nor the crossing partner given its own", "altered" in why)

post = {"blog": "fifteensquared", "url": "https://fifteensquared.net/x/", "date": "2008-01-02"}
read = puzzle()
H.fill(read, 1, "down", "COW", today="2026-11-06")
H.fill(read, 2, "down", "TEA", today="2026-11-06")
H.fill(read, 2, "down", "TEA", replace=True, blog="fifteensquared")
check("a write-up's answer loses the eye-read mark", read["solutions"]["hand"] == {"1-down": "2026-11-06"})
check("the write-up is named as the blog tool names it", H.writeup_detail(read, post) is None
      and read["solutions"]["origin"] == "writeup"
      and all(read["solutions"][k] == post[k] for k in ("blog", "url", "date"))
      and "partial" not in read["solutions"] and not provenance.check(read))
check("a second write-up is refused", "another" in (H.writeup_detail(read, {**post, "url": "https://x/"}) or ""))
solved = puzzle()
solved["solutions"] = {"origin": "model", "model": "m", "date": "2026-01-01", "check": "c",
                       "printed": {"1-across": "CAT"}, "partial": ["2-down"]}
H.fill(solved, 2, "down", "TEA", blog="fifteensquared")
check("on a model's file the write-up is what graded the light", H.writeup_detail(solved, post) is None
      and solved["solutions"]["graded"] == {"2-down": "fifteensquared"} and "hand" not in solved["solutions"]
      and solved["solutions"]["printed"] == {"1-across": "CAT"} and "blog" not in solved["solutions"])

# The check line counts the lights read from the write-up, not every light the file did not mark hand.
part = puzzle()
part["entries"][0]["solution"] = "CAT"  # held before the run, unmarked
H.fill(part, 2, "down", "TEA", blog="fifteensquared")
check("only the light read from the write-up is counted", H.writeup_detail(part, post) is None
      and part["solutions"]["check"].startswith("1 of 3 entries read from the write-up")
      and part["solutions"]["check"].endswith("2 already in the file")
      and part["solutions"]["graded"] == {"2-down": "fifteensquared"} and not provenance.check(part))
H.fill(part, 1, "down", "COW", blog="fifteensquared")
check("an earlier run's light stays counted", H.writeup_detail(part, post) is None
      and part["solutions"]["check"].startswith("2 of 3 "))
H.fill(part, 1, "down", "COW", today="2026-11-06")
check("an eye-read mark takes the light from the write-up's count", H.writeup_detail(part, post) is None
      and part["solutions"]["graded"] == {"2-down": "fifteensquared"} and part["solutions"]["check"].startswith("1 of 3 "))
whole = puzzle()
whole["solutions"] = {"origin": "writeup", **post, "check": "x", "partial": ["2-down"]}
H.adopt_writeup(whole, post)
H.fill(whole, 2, "down", "TEA", blog="fifteensquared")
check("a file the blog tool answered counts its lights as the write-up's", H.writeup_detail(whole, post) is None
      and whole["solutions"]["check"] == "3 of 3 entries read from the write-up, every crossing agreeing")

# A write refuses a new clue that opens with its own answer.
import puzzle_integrity
shown = puzzle()
shown["entries"][0]["clue"]["text"] = "\u2013 CAT \u2013 Pet"
flags = []
puzzle_integrity.check_new_led_answer(puzzle(), shown, flags)
check("a new clue showing its answer is flagged", [f[0] for f in flags] == ["SHAPE"])
flags = []
puzzle_integrity.check_new_led_answer(shown, shown, flags)
check("a held one is not", not flags)

seen = {"id": "times-1", "solutions": {"origin": "model", "model": "m", "date": "2026-01-01", "check": "c",
                                       "looked": {"1-across": {"answer": "CAT", "sure": 90, "flag": False}}},
        "entries": [{"number": 1, "direction": "across", "length": 3, "solution": "CAT", "clue": {"text": "c"},
                     "position": {"x": 0, "y": 0}}]}
check("a light read off the print sheds its second solve",
      H.fill(seen, 1, "across", "CAT", replace=True, today="2026-11-06") is None and "looked" not in seen["solutions"])

# --model: a wrong answer of a model's solve corrected from its clue stays the model's.
from groups import entry_id
solve = json.loads(Path("tools/fixtures/times-17379-model-solved.json").read_text())
cell_words = {}
for e in solve["entries"]:
    for i, rc in enumerate(H.cells(e)):
        cell_words.setdefault(rc, []).append((e, i))
marks = {**provenance.printed_answers(solve), **(solve["solutions"].get("graded") or {}),
         **(solve["solutions"].get("reopened") or {})}
light, at = next((e, i) for words in cell_words.values() if len(words) == 1 for e, i in words
                 if len(e.get("group") or []) <= 1 and entry_id(e) not in marks)
crossed = next(i for i, rc in enumerate(H.cells(light)) if len(cell_words[rc]) > 1)
other = lambda i: "".join(("Q" if c != "Q" else "X") if j == i else c for j, c in enumerate(light["solution"]))
row = lambda word: ("times-17379", light["number"], light["direction"], word)
light["annotation"], light["annotationWithheld"] = {"x": 1}, {"why": "about the old answer"}
lid, old = entry_id(light), light["solution"]
got, why = H.correct_model(copy.deepcopy(solve), [row(other(at))])
new = next(e for e in got["entries"] if entry_id(e) == lid)
check("a model's answer is corrected at an unchecked letter", why is None and new["solution"] == other(at))
check("its hint and withheld note go", "annotation" not in new and "annotationWithheld" not in new)
check("it is logged as the model's, not the print's", got["solutions"]["corrected"][-1]["was"] == old
      and lid not in (got["solutions"].get("printed") or {}) and "hand" not in got["solutions"])
got, why = H.correct_model(copy.deepcopy(solve), [row(other(crossed))])
check("one a crossing contradicts is refused", bool(why)
      and next(e for e in got["entries"] if entry_id(e) == lid)["solution"] == old)
check("the answer already there is refused", bool(H.correct_model(copy.deepcopy(solve), [row(old)])[1]))
check("a grid no model solved is refused", bool(H.correct_model(p, [("times-1", 2, "down", "TEN")])[1]))

# --grids: a solution grid typed by readers is taken whole, or not at all.
archive.held_file = lambda *a, **k: None    # no neighbours here
# The made-up grids below hold no words (OXE, WYA), so the word check is stubbed; a test of that check takes real_words().
flagged_real = archive.flagged_lights
archive.flagged_lights = lambda answers, enums, entries: [k for k, a in answers.items() if a == "TEB"]


@contextlib.contextmanager
def real_words():
    # The filed puzzles' own answers are left out: a fast shard has none of their files, and git would ask the remote for each in turn.
    none = {str(trove_solution_ocr.CORPUS_ROOT): frozenset()}
    with (mock.patch.object(archive, "flagged_lights", flagged_real), mock.patch.dict(trove_solution_ocr._CORPUS, none),
          mock.patch.dict(trove_solution_ocr._FILED, none)):
        yield


blank = puzzle()
for e in blank["entries"]:
    e["solution"] = None
blank["solutions"] = {"origin": "unsolved"}


def sheet(rows=("CAT", "O#E", "W#A"), number="1", caption="CROSSWORD SOLUTION 1"):
    return [{"caption": caption, "number": number, "grid": list(rows)}]


def typed(*sheets, day="2000-01-02", of=blank):
    return H.typed_answers(of, dict(zip("abc", sheets)), day)


check("three readers alike answer every light", typed(*[sheet()] * 3) ==
      ({"1-across": "CAT", "1-down": "COW", "2-down": "TEA"}, ["a", "b", "c"], None))
check("two alone do not", "not settled" in typed(sheet(), sheet())[2])
solved = copy.deepcopy(puzzle())
solved["solutions"] = {"origin": "model", "model": "m", "date": "2026-01-01", "check": "c"}
solved["entries"][2]["solution"] = "TEA"
check("two with a model's solve do", typed(sheet(), sheet(), of=solved)[0]["2-down"] == "TEA")
solved["entries"][2]["solution"] = "TEN"
check("an answer the model has otherwise holds the puzzle", "held as TEN" in typed(*[sheet()] * 3, of=solved)[2])
check("until a person looked", H.typed_answers(solved, dict(zip("abc", [sheet()] * 3)), "2000-01-02", replace=True)[0]["2-down"] == "TEA")
for name, got, said in (
        ("one reader alone is not enough", typed(sheet()), "one reader alone"),
        ("another number's grid is refused", typed(sheet(), sheet(number="2", caption="CROSSWORD SOLUTION 2")), "b: 0 grids"),
        ("a number the caption does not print is refused", typed(sheet(), sheet(caption="CROSSWORD SOLUTION 11")), "b: 0 grids"),
        ("other blocks are refused", typed(sheet(), sheet(("CAT", "O#E", "WAA"))), "row 3"),
        ("a letter typed two ways is not settled", typed(sheet(), sheet(("CAT", "O#E", "W#D")), sheet()), "1 letters not settled: row 3 column 3 A/D/A"),
        ("a letter not read is not settled", typed(sheet(), sheet(), sheet(("CAT", "O#E", "W#?"))), "1 letters not settled: row 3 column 3 A/A/?"),
        ("a page no later than the puzzle is refused", typed(sheet(), sheet(), day="2000-01-01"), "no later"),
                ("a held answer it contradicts refuses it", typed(*[sheet(("CUT", "O#E", "W#A"))] * 3, of=puzzle()), "held as CAT")):
    check(name, got[0] is None and said in got[2])
odd = [sheet(("CAT", "O#E", "W#B"))] * 3
check("no word one letter off a word holds the puzzle", "2-down TEB" in typed(*odd)[2])
check("until a person looked at it", H.typed_answers(blank, dict(zip("abc", odd)), "2000-01-02", replace=True)[0]["2-down"] == "TEB")
check("a number printed with its comma is the puzzle's",
      H.typed_grid({**blank, "number": 12345}, sheet(number="12345", caption="WINNERS OF PRIZE PUZZLE 12,345"))[1] is None)
check("nor is one with a space after it", H.typed_grid({**blank, "number": 12345}, sheet(number="12345", caption="SOLUTION 12, 345"))[1] is None)
eight = sheet(number="8", caption="CROSSWORD SOLUTION 8")
check("a number as many readers read otherwise is not the puzzle's",
      "read otherwise by c, d" in H.typed_answers(blank, {"a": sheet(), "b": sheet(), "c": eight, "d": eight}, "2000-01-02")[2])
check("one who reads it otherwise is outvoted", "otherwise" not in typed(sheet(), sheet(), eight)[2])
# A number no one can read for sure: a solve made from the clues names the grid by its letters, and nothing less does.
clues = copy.deepcopy(solved)
clues["entries"][2]["solution"] = "TEA"
blurred = [sheet(), eight, sheet(number=None, caption="CROSSWORD SOLUTION")]


def named(sheets, of=clues):
    return H.typed_answers(of, dict(zip("abcd", sheets)), "2000-01-02")


def regrid(*grids):
    return [[{**g[0], "grid": rows}] for g, rows in zip(blurred, grids)]


check("its letters name a grid whose number is blurred", named(blurred)[0] == {"1-across": "CAT", "1-down": "COW", "2-down": "TEA"})
check("and the lights that did are counted",
      H.named_by_letters(clues, dict(zip("abc", blurred)))[1] == {"agreed": 3, "solved": 3, "lights": 3})
check("two readers do not name one", "three are wanted" in named(blurred[:2])[2])
check("the blocks alone do not: it waits for a solve", "waits for a solve" in named(blurred, blank)[2])
part = copy.deepcopy(clues)
part["entries"][2]["solution"] = None
check("nor a solve of under 80% of the lights", "waits for a solve" in named(blurred, part)[2])
marked = copy.deepcopy(clues)
marked["solutions"]["printed"] = {"2-down": "TEA"}
check("an answer off a page is no part of the solve", "waits for a solve" in named(blurred, marked)[2])
other = regrid(*[["CAT", "O#E", "W#N"]] * 3)
check("an answer all read otherwise is another puzzle's", "2-down is solved TEA, typed TEN" in named(other)[2])
source_rows.SOURCE_ANSWER_WRONG[("times-1", "2-down")] = ("TEN", "TEA", "why")
check("but a proven misprint still names it",
      H.named_by_letters(clues, dict(zip("abc", other)))[1] == {"agreed": 2, "solved": 3, "lights": 3})
del source_rows.SOURCE_ANSWER_WRONG[("times-1", "2-down")]
# A misprint on record (Listener 3731): both readers typed the letter its row says is printed, the solve has the one it stands for.
slip = sheet(("CAT", "O#E", "W#N"))
check("with no row the letter is not settled", "1 letters not settled: row 3 column 3 N/N" in typed(slip, slip, of=clues)[2])
source_rows.SOURCE_ANSWER_WRONG[("times-1", "2-down")] = ("TEN", "TEA", "why")
check("with its row the misprint is put right", typed(slip, slip, of=clues)[0]["2-down"] == "TEA")
check("one reader alone does not settle it", typed(slip, of=clues)[0] is None)
check("nor two who differ", "not settled: row 3 column 3 N/A" in typed(slip, sheet(), of=clues)[2])
check("nor one who could not read it", "not settled: row 3 column 3 N/?" in typed(slip, sheet(("CAT", "O#E", "W#?")), of=clues)[2])
check("nor another letter typed there", "not settled: row 3 column 3 D/D" in typed(*[sheet(("CAT", "O#E", "W#D"))] * 2, of=clues)[2])
check("nor a letter of the word the row does not name", "not settled: row 2 column 3 A/A" in typed(*[sheet(("CAT", "O#A", "W#N"))] * 2, of=clues)[2])
astray = copy.deepcopy(clues)
astray["entries"][2]["solution"] = "TED"
check("nor a solve that has neither letter", "not settled: row 3 column 3 N/N" in typed(slip, slip, of=astray)[2])
check("nor is it, with no solve", "not settled" in typed(slip, slip)[2])
source_rows.SOURCE_ANSWER_WRONG[("times-1", "2-down")] = ("TOA", "TEA", "why")
check("and a row of one of two lights through the square names no misprint there",
      H.known_misprints({**clues, "entries": clues["entries"] + [{**clues["entries"][2], "number": 9}]}) == {})
del source_rows.SOURCE_ANSWER_WRONG[("times-1", "2-down")]
torn = regrid(["CAT", "O#E", "W#?"], ["CAT", "O#E", "W#A"], ["CAT", "O#E", "W#A"])
check("one square of a light unread leaves it named", named(torn)[0]["2-down"] == "TEA")
torn = regrid(["CAT", "O#?", "W#?"], ["CAT", "O#E", "W#A"], ["CAT", "O#E", "W#A"])
check("two do not", "2 squares not read" in named(torn)[2])

filed = copy.deepcopy(blank)
for e in filed["entries"]:
    e["solution"] = typed(*[sheet()] * 3)[0][entry_id(e)]
filed["solutions"]["origin"] = "published"
check("answers filed as the paper's pass provenance", not provenance.check(filed))
filed["solutions"]["namedByLetters"] = {"agreed": 3, "solved": 3, "lights": 3}
check("so do those named by their letters", not provenance.check(filed))
filed["solutions"]["namedByLetters"] = {"agreed": 4, "solved": 3, "lights": 3}
check("counts that cannot be are refused", any("namedByLetters" in f for f in provenance.check(filed)))

# A grid filed whole through --grids where some clues hold no light, or some lights no clue.
def through(of, lines=None, bars=None, write=False, rows=("CAT", "O#E", "W#A"), sources=None, put=None, multi=None):
    """What apply_grids says of `of`, three readers alike, writing nothing unless told; `put`, a dict, takes what it would write."""
    d = Path(tempfile.mkdtemp())
    for r in "abc":
        (d / "in" / r).mkdir(parents=True)
        (d / "in" / r / "1.json").write_text(json.dumps({"grids": [{**sheet(rows)[0], "multi": multi or []}]}))
    (d / "times-1.json").write_text(json.dumps(of))
    if bars:
        (d / "bars").mkdir()
        (d / "bars" / "1.json").write_text(json.dumps({"bars": bars}))
    find, H.puzzle_paths.find = H.puzzle_paths.find, lambda pid: d / "times-1.json"
    writer = H.write_puzzle_file
    if put is not None:
        H.write_puzzle_file = lambda path, puzzle: put.update(puzzle)
    try:
        got = H.apply_grids(d / "in", [("times-1", "2000-01-02", "https://x.org/")], write or put is not None,
                            lines_of=lines and {"1": lines}, bars=bars and d / "bars", sources_of=sources and {"1": sources})
    finally:
        H.puzzle_paths.find, H.write_puzzle_file = find, writer
    return got["refused"][0][1] if got["refused"] else "filed"


days = {**copy.deepcopy(blank), "offGrid": [{"clue": {"text": "day one", "enumeration": "4"}, "solution": "IBEX"},
                                            {"clue": {"text": "day two", "enumeration": "3"}, "solution": "EMU"}],
        # as the real file holds them: answers no light shows are already filed with who worked them out
        "solutions": {"origin": "published", "workedOut": {"1-offgrid": "unknown", "2-offgrid": "unknown"}}}
check("an answer off the grid already filed stays when the printed grid is filed (Listener 3367)", through(days) == "filed")
days["offGrid"][1]["solution"] = "EMUS"
check("but not one its clue counts otherwise", "2-offgrid: 'EMUS' is 4 letters, its clue counts 3" in through(days))
del days["offGrid"][1]["solution"]
check("nor does the print stand for one never answered", "2-offgrid: None is 0 letters" in through(days))
spare = {**copy.deepcopy(blank), "looseClues": True, "offGrid": [{"clue": {"text": "pet"}}, {"clue": {"text": "drink"}}]}
for e in spare["entries"]:
    e["clue"] = {"lines": []}
check("where every clue line has its light, the lights left over have none (Listener 3096)", through(spare, {"1-across": 1, "2-down": 2}) == "filed")
for name, lines in (("a line with no light", {"1-across": 1}), ("a line named twice", {"1-across": 1, "2-down": 1}),
                    ("a line the page has not", {"1-across": 1, "2-down": 2, "1-down": 3})):
    check(f"{name} is refused", "--lines does not name" in through(spare, lines))
both = copy.deepcopy(spare)
both["offGrid"][0]["bothWays"] = True
check("a line read both ways in its word square has an across and a down light (Listener 1068)",
      H.lines_fault(both, {"1-across": 1, "1-down": 1, "2-down": 2}) is None)
check("any other line has one", H.lines_fault(spare, {"1-across": 1, "1-down": 1, "2-down": 2}))
check("and it has neither one alone nor two the same way", H.lines_fault(both, {"1-across": 1, "2-down": 2})
      and H.lines_fault(both, {"1-down": 1, "2-down": 1, "1-across": 2}))

# One line clues several answers, each at a light of its own (Listener 2359's couplets of six)
couplet = copy.deepcopy(spare)
couplet["offGrid"] = [{"answers": 2, "clue": {"text": "pet and bovine"}}, {"clue": {"text": "drink"}}]
pair, left = {"1-across": 1, "1-down": 1, "2-down": 2}, {}
check("a line of two answers has two lights", H.lines_fault(couplet, pair) is None)
check("not one, nor three", H.lines_fault(couplet, {"1-across": 1, "2-down": 2}) and H.lines_fault(couplet, dict.fromkeys(pair, 1)))
check("and is filed", through(couplet, pair, put=left) == "filed")
check("its answer being its lights' joined", [line["solution"] for line in left["offGrid"]] == ["CATCOW", "TEA"]
      and [e["clue"]["lines"] for e in left["entries"]] == [[1], [1], [2]])

# Lights that hold another clue's answer, unchanged, as the printed solution lists them (Listener 2644: "1 7D; 7 4D; ...")
strayed = {**copy.deepcopy(blank), "preamble": "Some answers are not where they should be.",
           "preambleGrants": [{"grants": ["clueElsewhere"], "clues": ["1-across", "1-down"], "words": "Some answers are not where they should be"}]}
for e, text in zip(strayed["entries"], ("Bovine", "Pet", "Drink")):
    e["clue"] = {"text": text, "enumeration": "3"}
swap, left = {"1-across": "1-down", "1-down": "1-across"}, {}
check("lights that hold each other's answers are filed", through(strayed, sources=swap, put=left) == "filed")
check("each clue stays where it is printed", [e["clue"]["text"] for e in left["entries"]] == ["Bovine", "Pet", "Drink"])
check("and has its own answer, not the one entered at its number",
      {e["clue"]["text"]: e["solution"] for e in H.annotation.puzzle_as_read(left)["entries"]} == {"Pet": "CAT", "Bovine": "COW", "Drink": "TEA"})
check("a light not listed keeps its own clue", "wordplaySource" not in left["entries"][2])
for name, sources, why in (("a clue left without an answer", {"1-across": "1-down"}, "1-across, 1-down"),
                           ("a clue given two", {"1-across": "1-down", "1-down": "1-across", "2-down": "1-across"}, "2-down"),
                           ("a light of its own clue", {"1-across": "1-across"}, "the clue of its own number"),
                           ("a light the page has not", {"1-across": "9-down", "9-down": "1-across"}, "no light of the puzzle: 9-down")):
    check(f"{name} is refused", why in through(strayed, sources=sources))
check("so is one where the preamble does not say so", "does not say" in through({**strayed, "preambleGrants": []}, sources=swap))
longer = copy.deepcopy(strayed)
longer["entries"][0]["clue"]["enumeration"] = "4"
check("and a clue whose count is not its answer's", "whose clue is for (4)" in through(longer, sources=swap))
hinted = {**strayed, "entries": [{**e, "annotation": {"definitions": []}} for e in strayed["entries"]]}
H.source_clues(hinted, {"1-across": "1-down", "2-down": None})
check("a hint made from another clue goes, and no other", ["annotation" in e for e in hinted["entries"]] == [False, True, True])

# Words that step about an open grid by the increments at its edges have no bars to run between (Listener 1929)
stepping = {**blank, "preamble": "The positions of subsequent letters are derived by the addition or subtraction of the "
            "appropriate increments.", "squareLabels": [[""] * 3] * 3, "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "looseClues": True,
            "openGrid": True, "edgeLabels": {"top": {"labels": ["1(1)", "2(1)", "3(1)"]}, "left": {"labels": ["1(1)", "2(1)", "3(1)"]}},
            "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []}, "solution": None}
                        for y in range(3)],
            "offGrid": [{"heading": "ADDITION", "label": "1,1", "clue": {"text": "x", "enumeration": "3"}},
                        {"label": "2,1R", "clue": {"text": "y", "enumeration": "3"}},
                        {"heading": "SUBTRACTION", "label": "1,2", "clue": {"text": "z", "enumeration": "3"}}]}
runs, stood = {"1-offgrid": "AEI", "2-offgrid": "GFB", "3-offgrid": "DCH"}, ("ABC", "DEF", "GHI")
check("words that step by the increments are filed without bars", through(stepping, runs, rows=stood) == "filed")
check("not one that does not read along them", "1-offgrid: AEH does not read along the increments" in through(stepping, {**runs, "1-offgrid": "AEH"}, rows=stood))
check("nor where the page does not say which way they go",
      "no `heading`" in through({**stepping, "offGrid": [{k: v for k, v in one.items() if k != "heading"} for one in stepping["offGrid"]]}, runs, rows=stood))
check("and a page that does not say its words step still wants its bars",
      "--bars does not give the bars" in through({**stepping, "preamble": "The bars are to be found."}, runs, rows=stood))

# A square no clue answers and the print fills, as the centres of a solid's faces, is read as the print has it
centred = {**blank, "unclued": [{"number": 9, "direction": "across", "position": {"x": 1, "y": 1}, "length": 1}]}
check("an unclued square's letter is read (Listener 1757)", H.typed_grid(centred, sheet(("CAT", "OXE", "W#A")))[1] is None)
check("and no block is taken there", H.typed_grid(centred, sheet())[1] is not None)

# Several lights answer one clue line (Listener 2534): the print's answers make the line's anew, in the order it is filed in
several = {"entries": [{"number": n, "direction": "across", "clue": {"lines": [1]}, "solution": w} for n, w in ((1, "CAT"), (2, "DELAMARE"))],
           "offGrid": [{"answers": 2, "clue": {"text": "x"}, "solution": "DELAMARECAT"}]}
prints = {"1-across": "CAT", "2-across": "DELAWARE"}
check("a line's answer is rebuilt from its lights", H.shared_lines(several, prints) == {"1-offgrid": "DELAWARECAT"})
check("one the print leaves alone stays", H.shared_lines(several, {**prints, "2-across": "DELAMARE"}) == {})
alone = {"entries": several["entries"][:1], "offGrid": [{"clue": {"text": "See 1"}, "noAnswer": True}, {"clue": {"text": "x"}, "solution": "CAT"}]}
alone["entries"] = [{**alone["entries"][0], "clue": {"lines": [2]}}]
check("a line with one light follows it, counted with the lines that ask for nothing", H.shared_lines(alone, {"1-across": "COT"}) == {"2-offgrid": "COT"})
several["offGrid"][0]["solution"] = "DELAMAREDOG"
check("one that was never its lights' is not made up", H.shared_lines(several, prints) == {})
several["offGrid"][0].update(solution="DELAMARECAT", annotation={"wordplay": {}})
check("nor one with a hint of the old answer", H.shared_lines(several, prints) == {})

# An open grid's clues name no light: the bars of its printed solution cut it into runs, one to each clue line
cut = {"id": "times-1", "number": 1, "preamble": "Direction sometimes necessitates reversal of answers.", "dimensions": {"cols": 3, "rows": 2}, "openGrid": {"way": "either"}, "entries": [
    {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 3} for n in (1, 2)]}


def unread(*of):
    """Why lines_entered refuses, or None."""
    return H.lines_entered(*of)[1]


rows_, cuts, own_words = {"1-across": "CAT", "2-across": "OWE"}, ["r..", "..."], {"1-offgrid": "TA", "2-offgrid": "OWE", "3-offgrid": "CO", "4-offgrid": "AW", "5-offgrid": "TE"}
check("every run between the bars answers a line", unread(cut, rows_, own_words, cuts) is None)
backward = {**own_words, "2-offgrid": "EWO"}
check("one whose letters stand from the far end is entered so (Listener 3471)", H.lines_entered(cut, rows_, backward, cuts)[0]["2-offgrid"] == "OWE")
check("but not on a page that reverses none", "is no run" in unread({**cut, "preamble": "All clues are normal."}, rows_, backward, cuts))
check("an answer across a bar is no run", "2-offgrid: CAT is no run" in unread(cut, rows_, {**own_words, "2-offgrid": "CAT"}, cuts))
check("nor is a run two lines answer", "5-offgrid: CO is no run left" in unread(cut, rows_, {**own_words, "5-offgrid": "CO"}, cuts))
check("a run no line answers is refused", unread(cut, rows_, {k: w for k, w in own_words.items() if w != "OWE"}, cuts).endswith(": OWE"))
check("and so are lines without the solution's bars", "--bars does not give" in unread(cut, rows_, own_words, None))
framed = {"preamble": "Around the unclued perimeter is a title.", "dimensions": {"cols": 4, "rows": 3}, "entries": [
    {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 4} for n in (1, 2, 3)]}
around = {"1-across": "ABCD", "2-across": "EOXF", "3-across": "GHIJ"}
inner = {"1-offgrid": "EOXF", "2-offgrid": "BOH", "3-offgrid": "CXI"}
check("an unclued perimeter needs no line (Listener 3499)", unread(framed, around, inner, ["...."] * 3) is None)
check("one the preamble does not call so does", "ABCD" in unread({**framed, "preamble": "A title."}, around, inner, ["...."] * 3))
opened = {**copy.deepcopy(blank), "openGrid": {"way": "either"}, "offGrid": [{"clue": {"text": "pet"}}, {"clue": {"text": "drink"}}]}
check("an open grid's lines are answered all or none", "--lines does not give an answer for each clue line" in through(opened, {"1-offgrid": "CAT"}, ["..."] * 3))
check("and by the runs there are", "2-offgrid: DOG is no run" in through(opened, {"1-offgrid": "CAT", "2-offgrid": "DOG"}, ["..."] * 3))

# Each clue of a `cited` page prints the squares of its answer's letters, so the grid says every answer (Listeners 1495, 1522, 1539, 1653)
told_squares = {**{k: v for k, v in blank.items() if k != "entries"}, "openGrid": {"way": "cited"}, "dimensions": {"cols": 3, "rows": 3},
                "preamble": "Answers to clues are to be entered in squares listed; squares not listed are to be blacked in.",
                "entries": [{"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 3, "clue": {"lines": []}} for n in (1, 2, 3)],
                "offGrid": [{"clue": {"text": "0000, 0100, 0200 Pet", "enumeration": "3"}}, {"clue": {"text": "0001, 0002, 0201, 0202 In disorder", "enumeration": "4"}}]}
check("answers are read at the squares their clues print", through(told_squares) == "filed")
check("none is given for a clue that prints them all", "names every square" in through(told_squares, {"1-offgrid": "CAT"}))
wider = copy.deepcopy(told_squares)
wider["offGrid"][0]["clue"] = {"text": "0000, 0100, 0200, 0101 Pet", "enumeration": "4"}
check("the unlisted squares are the black ones of the print", "its blocks are not" in through(wider))

# A page that sorts its letters into diagrams (Listener 2657): the print shows each diagram's letters, and the kept fill the words
sorts = {"id": "times-1", "number": 1, "dimensions": {"cols": 5, "rows": 2}, "lightPaths": "line", "looseClues": True, "openGrid": {"ownNames": True},
         "preamble": "The letters of the alphabet have been divided into two categories, labelled I and II. Letters in category I (which includes A) "
                     "are to be entered in diagram I: similarly, those in category II (which includes B). The normal order of the letters in the "
                     "lights, apart from this division, is preserved.",
         "bars": ["....."] * 2, "squareLabels": [[""] * 5] * 2, "solutions": {"origin": "unsolved"},
         "marked": [{"x": x + by, "y": y, "text": text} for by in (0, 3) for x, y, text in ((0, 0, "1"), (1, 0, "2"), (0, 1, "3"))],
         "entries": [{"number": 2 * y + k + 1, "direction": "across", "position": {"x": 3 * k, "y": y}, "length": 2, "clue": {"lines": []}}
                     for y in (0, 1) for k in (0, 1)],
         "offGrid": [{**head, "label": label, "clue": {"text": "x", "enumeration": "4"}}
                     for head, label in (({"heading": "Across"}, "1"), ({}, "3"), ({"heading": "Down"}, "1"), ({}, "2"))]}
sorted_fill = dict(zip(("1-offgrid", "2-offgrid", "3-offgrid", "4-offgrid"), (
    {"answer": "BACE", "path": "3,0 0,0 4,0 1,0"}, {"answer": "DIFO", "path": "3,1 0,1 4,1 1,1"},
    {"answer": "BADI", "path": "3,0 0,0 3,1 0,1"}, {"answer": "CEFO", "path": "4,0 1,0 4,1 1,1"})))
shows = {(x, y): ch for y, row in enumerate(("AE BC", "IO DF")) for x, ch in enumerate(row) if ch != " "}


def by_print(letters=shows, fits=True, sure=-99, **change):
    """sorted_lines of the page under `letters`, with a kept fill changed by `change`; None keeps no line."""
    home = Path(tempfile.mkdtemp())
    laid = {cid: line for cid, line in (sorted_fill | {f"{k[1:]}-offgrid": v for k, v in change.items()}).items() if line}
    (home / "times-1.json").write_text(json.dumps(laid))
    was = H.kept_fill.kept, H.kept_fill.folder, H.open_grid.SURE
    H.kept_fill.kept, H.kept_fill.folder, H.open_grid.SURE = lambda pid: fits, lambda: home, sure
    try:
        return H.sorted_lines(copy.deepcopy(sorts), letters)
    finally:
        H.kept_fill.kept, H.kept_fill.folder, H.open_grid.SURE = was


told_, why_ = by_print()
check("a print that is square for square what the kept fill lays gives its answers", why_ is None and told_["1-offgrid"] == ("BACE", "3,0 0,0 4,0 1,0"))
check("one square printed otherwise refuses them all", by_print({**shows, (1, 1): "U"}) == (
    None, "1 squares are not printed as the fill lays them: row 2 column 2 U, laid O"))
check("so does a square the fill lays two ways", "laid O/U" in by_print(l4={"answer": "CEFU", "path": "4,0 1,0 4,1 1,1"})[1])
check("and letters out of their order, though each square is as printed", "faults in the fill" in by_print(
    l1={"answer": "BECA", "path": "3,0 1,0 4,0 0,0"})[1])
check("and a fill its crossings do not prove", "faults in the fill" in by_print(sure=20)[1])
check("and a clue the fill leaves", "2-offgrid has no answer" in by_print(l2=None)[1])
check("and a fill of other clues", "no fill is kept" in by_print(fits=False)[1])
entered = copy.deepcopy(sorts)
for e, word in zip(entered["entries"], ("AE", "BC", "IO", "DF")):
    e["solution"] = word
for item, line in zip(entered["offGrid"], sorted_fill.values()):
    item["solution"], item["path"] = line["answer"], line["path"]
check("the print shows none of the words", provenance.unprinted_lines(entered) == list(sorted_fill))
check("and shows them where no letters are sorted", not provenance.unprinted_lines({**entered, "preamble": ""}))

# A barred grid has no blocks: the thick lines read off the print must be its own, every one.
own = ["r..", "..b", "..."]
barred = {**copy.deepcopy(blank), "bars": own, "dimensions": {"cols": 3, "rows": 3}}
full = [sheet(("CAT", "OXE", "WYA"))] * 3


def lined(bars, *sheets, of=barred):
    return H.typed_answers(of, dict(zip("abc", sheets)), "2000-01-02", bars=bars)


check("a barred grid on its own bars is answered", lined(own, *full)[0]["2-down"] == "TEA")
check("one no reader finds a number for is known by its bars",
      lined(own, *[sheet(("CAT", "OXE", "WYA"), None, None)] * 3)[0]["1-down"] == "COW")
check("one side more or less is another grid", "1 bars are not" in lined(["+..", "..b", "..."], *full)[2])
check("no bars read, no answers", "no bars" in lined(None, *full)[2])

# A print that leaves out a bar of the puzzle's own grid (Listener 3096): only where a row says so on two readings of the puzzle's page.
held_table, H.MISSING_BARS = H.MISSING_BARS, Path(tempfile.mkdtemp()) / "solution_bars_missing.tsv"
mark = hashlib.sha256("".join(f"{r}\n" for r in own).encode()).hexdigest()[:16]


def short(bars, *rows):
    H.MISSING_BARS.write_text("puzzle\tbar\treadings\tseen\n" + "".join("\t".join(r) + "\n" for r in rows))
    return lined(bars, *full)


told = ("times-1", "row 1 column 1 right", f"a.grid {mark}, b.grid {mark}", "looked at enlarged")
lacks = ["...", "..b", "..."]
check("a bar the print leaves out holds it", "1 bars are not" in short(lacks)[2])
check("a row on two readings of the puzzle's page lets it be missing", (short(lacks, told)[0] or {}).get("2-down") == "TEA")
for name, got, said in (
        ("another puzzle's row does not", short(lacks, ("times-2", *told[1:])), "1 bars are not"),
        ("nor one reading of the page", short(lacks, (*told[:2], f"a.grid {mark}", "x")), "wants two readings"),
        ("nor one reading named twice", short(lacks, (*told[:2], f"a.grid {mark}, a.grid {mark}", "x")), "wants two readings"),
        ("nor readings of other bars than the file has", short(lacks, (*told[:2], f"a.grid {mark}, b.grid {'0' * 16}", "x")), "wants two readings"),
        ("a second bar missing still holds it", short(["...", "...", "..."], told), "1 bars are not the puzzle's: row 2 column 3 below"),
        ("a bar the print has over is a fault whatever a row says",
         short(["rr.", "..b", "..."], ("times-1", "row 1 column 2 right", *told[2:])), "does not: row 1 column 2 right"),
        ("and beside a bar left out", short([".r.", "..b", "..."], told), "1 bars are not the puzzle's: row 1 column 2 right"),
        ("a row for a bar the print has is stale", short(own, told), "does not: row 1 column 1 right")):
    check(name, got[0] is None and said in got[2])
H.MISSING_BARS = held_table
filed_puzzles = [line.split("\t") for line in held_table.read_text().splitlines()[1:]]
check("each row on file says what was seen", all(len(r) == 4 and r[3] for r in filed_puzzles))


# A bar only the print has (Listener 3055): only where a row cites the page read, and the clue counts the light the bar makes.
held_table, H.ADDED_BARS = H.ADDED_BARS, Path(tempfile.mkdtemp()) / "solution_bars_added.tsv"
over = {**copy.deepcopy(barred), "bars": ["r..", "...", "..."]}


def adopted(bars, *rows, count="2", url="https://x.org/GM1&u", of=over):
    """(why not, the puzzle after) of a 3x3 whose 2-down counts `count`, `rows` on file."""
    H.ADDED_BARS.write_text("puzzle\tbar\tsolution\tlight\tseen\n" + "".join("\t".join(r) + "\n" for r in rows))
    got = copy.deepcopy(of)
    next(e for e in got["entries"] if entry_id(e) == "2-down")["clue"]["enumeration"] = count
    return H.adopt_bars(got, bars, url), got


cited, has = ("times-1", "row 2 column 3 below", "GM1", "2-down", "looked at enlarged"), ["r..", "..b", "..."]
why, got = adopted(has, cited)
check("a bar only the print has is taken on its row", why is None and got["bars"] == has and H.bars_fault(got, has) is None)
check("its light is cut to it, and the bar listed", got["barsLeftOut"] == {"added": [[1, 2, "b"]]}
      and [e["length"] for e in got["entries"] if entry_id(e) == "2-down"] == [2])
for name, (why, got), said in (
        ("not off another page", adopted(has, cited, url="https://x.org/GM2"), "not the one it cites"),
        ("nor where the print lacks it", adopted(["r..", "...", "..."], cited), "the print has no such bar"),
        ("nor where no clue counts the light it makes", adopted(has, cited, count="3"), "2-down counts 3, and the bar makes it 2"),
        ("nor where the clue has no count", adopted(has, cited, count=""), "counts nothing"),
        ("nor where the puzzle has it", adopted(has, cited, of=barred), "has it already"),
        ("nor for a light it does not cut", adopted(has, (*cited[:3], "1-down", "x")), "does not cut 1-down")):
    check(name, said in (why or "") and "barsLeftOut" not in got)
why, got = adopted(has, ("times-2", *cited[1:]))
check("another puzzle's row takes nothing, and the bar holds the print", why is None and "1 bars are not" in H.bars_fault(got, has))
why, got = adopted([".r.", "..b", "..."], cited)
check("every other side still holds it", why is None and "2 bars are not" in H.bars_fault(got, [".r.", "..b", "..."]))
H.ADDED_BARS = held_table
check("each added bar on file cites a page and says what was seen", all(
    len(r) == 5 and re.fullmatch(r"row \d+ column \d+ (right|below)", r[1]) and all(r)
    for r in (line.split("\t") for line in held_table.read_text().splitlines()[1:])))
noted = copy.deepcopy(blank)
noted["entries"][2]["annotationWithheld"] = {"why": "its answer is not filed", "clue": noted["entries"][2]["clue"].get("text", "")}
written, keep = [], H.write_puzzle_file
H.write_puzzle_file = lambda path, filled: written.append(filled)
try:
    said = through(noted, write=True)
finally:
    H.write_puzzle_file = keep
check("a note on why a light has no hint goes when the print answers it", said == "filed"
      and [e["solution"] for e in written[0]["entries"]] == ["CAT", "COW", "TEA"] and "annotationWithheld" not in written[0]["entries"][2])


# A misprinted number (Listener 3492's solution is headed "4392: Crewel by Kea"): the title, the setter and the bars name it.
crewel = {**barred, "number": 3492, "title": "Crewel", "setter": "Kea"}


def headed(caption, number="4392", of=crewel, bars=own):
    return lined(bars, *[sheet(("CAT", "OXE", "WYA"), number, caption)] * 3, of=of)


check("two figures swapped under its own title and setter", (headed("Solution to 4392: Crewel by Kea")[0] or {}).get("2-down") == "TEA")
check("one figure wrong", (headed("Solution to 3482: Crewel by Kea", "3482")[0] or {}).get("2-down") == "TEA")
for name, got in (("another setter's", headed("Solution to 4392: Crewel by Mango")), ("another title", headed("Solution to 4392: Tapestry by Kea")),
                  ("a title that is part of a word", headed("Solution to 4392: Crewelwork by Kea")),
                  ("a number further off", headed("Solution to 4329: Crewel by Kea", "4329")),
                  ("a number the caption does not print", headed("Solution to 3492A: Crewel by Kea")),
                  ("one with no title of its own", headed("Solution to 4392: Crewel by Kea", of={**crewel, "title": None})),
                  ("one with blocks", H.typed_answers({**blank, "number": 3492, "title": "Crewel", "setter": "Kea"},
                                                      dict(zip("abc", [sheet(number="4392", caption="4392: Crewel by Kea")] * 3)), "2000-01-02"))):
    check(f"{name} is not the puzzle's", got[0] is None and "grids under No 3492" in got[2])
check("nor on other bars", "bars are not" in headed("Solution to 4392: Crewel by Kea", bars=["+..", "..b", "..."])[2])

# A solution headed with the next puzzle's number (Listener 3571's is headed 3572): a row on file and the bars of both puzzles say so.
slip_dir = Path(tempfile.mkdtemp())
slips, find_was = H.CAPTION_SLIPS, H.puzzle_paths.find


def slipped(row=("listener-3571", "3572", "the bars looked at"), typed_bars=own, captioned=("...", "...", "..."), caption="Solution to No 3572 Balance"):
    """Whether typed_grid takes a grid captioned 3572 as 3571's; `captioned` the bars filed for 3572, None where it is not filed."""
    H.CAPTION_SLIPS = slip_dir / "slips.tsv"
    H.CAPTION_SLIPS.write_text("puzzle\tcaptioned\tseen\n" + ("\t".join(row) + "\n" if row else ""))
    (slip_dir / "listener-3572.json").write_text(json.dumps({"id": "listener-3572", "bars": captioned and list(captioned)}))
    H.puzzle_paths.find = lambda pid: slip_dir / "listener-3572.json" if captioned and pid == "listener-3572" else None
    try:
        return H.typed_grid({**barred, "id": "listener-3571", "number": 3571, "title": "Misery", "setter": "Mass"}, [
            {**sheet(("CAT", "OXE", "WYA"), "3572", caption)[0], "bars": typed_bars}])[0] is not None
    finally:
        H.CAPTION_SLIPS, H.puzzle_paths.find = slips, find_was


check("a recorded slip of the caption on the puzzle's own bars", slipped())
for name, got in (("a caption no row names", slipped(row=None)), ("a row of another puzzle", slipped(row=("listener-3570", "3572", "x"))),
                  ("a row that says nothing seen", slipped(row=("listener-3571", "3572", ""))),
                  ("a bar that is not the puzzle's", slipped(typed_bars=["+..", *own[1:]])), ("no bars typed", slipped(typed_bars=None)),
                  ("bars the captioned puzzle has too", slipped(captioned=own)), ("a captioned puzzle not filed", slipped(captioned=None)),
                  ("a number the caption does not print", slipped(caption="Solution to Balance"))):
    check(f"{name} is no slip", not got)
check("each slip on file says what was seen", all(len(line.split("\t")) == 3 and line.split("\t")[2] for line in slips.read_text().splitlines()[1:]))

# Greek answers are typed in Greek, and no other puzzle's are (Listener 261).
greek = {**copy.deepcopy(blank), "alphabet": "greek"}
check("a Greek grid", (typed(*[sheet(("ΝΑΙ", "Ο#Σ", "Ω#Α"))] * 3, of=greek)[0] or {}).get("1-down") == "ΝΟΩ")
check("not in our letters", "neither a letter" in typed(*[sheet()] * 3, of=greek)[2])
check("nor Greek in a plain puzzle", "neither a letter" in typed(*[sheet(("ΝΑΙ", "Ο#Σ", "Ω#Α"))] * 3)[2])

# A numerical's counts may be those of the words its clues lead to (Listener 2987), and its lights with no clue are filled (1697).
primes = {**copy.deepcopy(barred), "numeric": True, "preamble": "Each clue leads to words of the indicated length."}
primes["entries"][0]["clue"]["enumeration"] = "7"
figures = [sheet(("123", "456", "789"))] * 3
check("counts of the clue's words say no light's length", lined(own, *figures, of=primes)[0]["1-across"] == "123")
check("other counts do", "1-across counts 7" in lined(own, *figures, of={**primes, "preamble": "Every light is a prime."})[2])
rest = {**primes, "unclued": [{"cells": [{"x": 1, "y": 1}, {"x": 1, "y": 2}]}]}
check("a light with no clue is filled with the rest", lined(own, *figures, of=rest)[0]["1-unclued"] == "58")
check("on three readings alike", "not settled: row 2 column 2 5/5/0" in lined(own, *figures[:2], sheet(("123", "406", "789")), of=rest)[2])
rest["unclued"][0]["solution"] = "59"
check("and never over an answer it has", "1-unclued is held as 59" in lined(own, *figures, of=rest)[2])

# A model's solve of twenty lights the print spells names the puzzle, whatever number stands over the grid.
wide = {"id": "times-1", "number": 1, "date": "2000-01-01", "dimensions": {"cols": 3, "rows": 20}, "bars": ["..."] * 20,
        "solutions": {**solved["solutions"]}, "entries": [entry(i + 1, "across", 0, i, "CAT", "CAT") for i in range(20)]}
other = sheet(["CAT"] * 19 + ["COT"], number="7", caption="CROSSWORD SOLUTION 7")
check("nineteen of twenty lights as solved name a barred one",
      H.named_by_letters(wide, {"a": other, "b": other})[1] == {"agreed": 19, "solved": 20, "lights": 20})
check("one reader alone does not", "two are wanted" in H.named_by_letters(wide, {"a": other})[2])
check("nor do answers off a page", "waits for a solve" in H.named_by_letters(
    {**wide, "solutions": {**wide["solutions"], "graded": {f"{i + 1}-across": "paper" for i in range(20)}}},
    {"a": other, "b": other})[2])
check("its bars and its number then do not hold it", "held as CAT, typed COT" in H.typed_answers(
    wide, {"a": other, "b": other, "c": other}, "2000-01-02", bars=["r.."] * 20)[2])
number = copy.deepcopy({**blank, "numeric": True})
check("a numerical's figures are read", H.typed_grid(number, sheet(("123", "4#5", "6#7")))[1] is None)
check("and its letters are not", "figure" in H.typed_grid(number, sheet())[1])
themed = {**blank, "digits": True, "preamble": "Figures are entered."}
check("a themed grid that waives figures holds both", H.typed_grid(themed, sheet(("1AT", "O#E", "W#A")))[1] is None)
# A square of several characters: `*` in the rows, and what it holds in `multi`
packed = {**blank, "preamble": "Two letters go in one square.", "preambleGrants": [{"grants": ["fullSquares"], "words": "Two letters go in one square"}]}


def packs(multi, rows=("C*T", "O#E", "W#A"), of=packed):
    return H.typed_grid(of, [{**sheet(rows)[0], "multi": multi}])


check("a square of two letters is read whole", packs([[1, 2, "ar"]])[0][0] == ["C", "AR", "T"])
check("only where the preamble grants it", "the preamble is not read to say so" in packs([[1, 2, "AR"]], of=blank)[1])
check("a star that is not listed is refused", "not those `multi` lists" in packs([[1, 1, "AR"]])[1])
check("so is a square listed twice", "not those `multi` lists" in packs([[1, 2, "AR"], [1, 2, "AS"]])[1])
check("and a star with no list", packs([])[1] is not None)
check("figures in it want the waiver", "neither a letter" in packs([[1, 2, "10"]])[1])
check("with it they stand", packs([[1, 2, "10"]], of={**packed, "digits": True, "preamble": packed["preamble"] + " Figures are entered."})[1] is None)
check("a minus sign wants its own", "neither a letter" in packs([[1, 2, "-1"]], of={**packed, "digits": True})[1])
# A whole value to a square (`squaresHold`): every square of a page of playing cards is `*`, its rank and suit in `multi`
CARDS = {**copy.deepcopy(blank), "numeric": True, "squaresHold": "card", "dimensions": {"cols": 3, "rows": 2},
         "entries": [{**entry(n, way, x, y, "K" * size, None), "clue": {"text": "20"}}
                     for n, way, x, y, size in ((1, "across", 0, 0, 2), (1, "down", 0, 0, 2), (2, "across", 1, 1, 1))],
         "unclued": [{"cells": [{"x": 2, "y": 0}]}, {"cells": [{"x": 2, "y": 1}]}]}
DEALT = {(1, 1): "10H", (1, 2): "2D", (1, 3): "7S", (2, 1): "AC", (2, 2): "kd", (2, 3): "9C"}


def deal(of=CARDS, first="10H"):
    """typed_grid of `of` on the cards dealt, `first` in place of the first."""
    return H.typed_grid(of, [{**sheet(("***", "***"))[0], "multi": [[y, x, card] for (y, x), card in {**DEALT, (1, 1): first}.items()]}])


check("a card to a square is read whole", deal()[0] is not None and deal()[0][0] == ["10H", "2D", "7S"] and deal()[0][1] == ["AC", "KD", "9C"])
check("only where the puzzle says its squares hold cards", "the preamble is not read to say so" in deal(
    {k: v for k, v in CARDS.items() if k != "squaresHold"})[1])
for no_card in ("11H", "1H", "9X", "K", "10", "9HH", "H9", "9H/2D"):
    check(f"{no_card} is no card", "no card" in (deal(first=no_card)[1] or ""))
check("nor is a lone character in the rows", "no card" in (H.typed_grid(CARDS, [{**sheet(("7**", "***"))[0], "multi": [
    [y, x, card] for (y, x), card in DEALT.items() if (y, x) != (1, 1)]}])[1] or ""))
check("a square not read is not a wrong card", H.typed_grid(CARDS, [{**sheet(("?**", "***"))[0], "multi": [
    [y, x, card] for (y, x), card in DEALT.items() if (y, x) != (1, 1)]}])[1] is None)
check("a card is no value of two digits", "no number of two digits" in (deal({**CARDS, "squaresHold": "two digits"})[1] or ""))
taken, dealt = {}, [[y, x, card] for (y, x), card in DEALT.items()]
check("three readers alike file a card a square", through(CARDS, rows=("***", "***"), multi=dealt, put=taken) == "filed")
check("every light is filed with its cut, one of one square too", [(e["solution"], e.get("split")) for e in taken.get("entries", ())] ==
      [("10H2D", "10H/2D"), ("10HAC", "10H/AC"), ("KD", "KD")])
check("and so is a light with no clue", [(u["solution"], u.get("split")) for u in taken.get("unclued", ())] == [("7S", "7S"), ("9C", "9C")])
check("a typing of no card files nothing", "no card" in through(CARDS, rows=("***", "***"), multi=[[1, 1, "K"]] + dealt[1:]))
flags = []
one = entry(1, "across", 0, 0, "123", "123")
H.puzzle_integrity.check_length({"id": "listener-1", "numeric": True, "entries": [one]}, [one], flags)
check("a count over figures is the figures'", not flags)
poor = sheet(["CAT"] * 17 + ["COT"] * 3)
check("seventeen are too few", "is solved CAT, typed COT" in H.named_by_letters(wide, {"a": poor, "b": poor})[2])
plain = {k: v for k, v in wide.items() if k != "bars"}
check("a blocked one whose answers go in as they are wants three readers and every light",
      "three are wanted" in H.named_by_letters(plain, {"a": other, "b": other})[2]
      and "is solved CAT, typed COT" in H.named_by_letters(plain, {"a": other, "b": other, "c": other})[2])
plain["entries"] = [{**plain["entries"][0], "alteration": {"from": "ACT", "steps": [{"op": "anagram"}]}}] + plain["entries"][1:]
check("one whose file has an altered answer does not", H.named_by_letters(plain, {"a": other, "b": other})[1]["agreed"] == 19)

# --altered: the answers whose entry the puzzle's instructions change.
coded = copy.deepcopy(barred)
coded["entries"][2]["clue"]["enumeration"] = "4"
own_word = {"2-down": {"from": "TEAK", "steps": [{"op": "deletion"}]}}
check("a count that is not the light's is refused", "counts 4 on a light of 3" in lined(own, *full, of=coded)[2])
check("nor is it once --altered gives the answer counted",
      H.typed_answers(coded, dict(zip("abc", full)), "2000-01-02", bars=own, altered=own_word)[0]["2-down"] == "TEA")


def altered(words, was="CAT"):
    p = copy.deepcopy(barred)
    for e, word in zip(p["entries"], ("CAT", "COW", "TEA")):
        e["solution"] = word
    p["entries"][0]["alteration"] = {"from": "ACT", "steps": [{"op": "anagram"}]}
    return H.alter(p, {"1-across": was, "1-down": "COW"}, words), p["entries"]


check("the answer is kept beside the entry printed", altered(own_word)[0] is None
      and altered(own_word)[1][2]["alteration"] == own_word["2-down"])
check("an answer that does not turn into the entry is refused",
      "does not turn" in altered({"2-down": {"from": "TOAD", "steps": [{"op": "deletion"}]}})[0])
check("an answer of no light is refused", "names no light" in altered({"9-down": own_word["2-down"]})[0])
check("the file's alteration stands on the entry it ended on", "alteration" in altered({})[1][0])
check("and goes from a light the print enters otherwise", "alteration" not in altered({}, was="TAC")[1][0])
check("another number over it refuses it", lined(own, *[sheet(("CAT", "OXE", "WYA"), "2", "SOLUTION 2")] * 3)[0] is None)
check("a letter one reader of three has otherwise is not settled", "not settled" in lined(own, *full[:2], sheet(("CAT", "OXE", "WYB")))[2])
# Two readers are enough where the answers worked out from the clues, jumbled, make the letters they typed.
def two(altered):
    return H.typed_answers(barred, dict(zip("ab", full)), "2000-01-02", bars=own, altered=altered)


jumbles = {"1-across": {"from": "ACT", "steps": [{"op": "anagram"}]}, "1-down": {"from": "COW"},
           "2-down": {"from": "ATE", "steps": [{"op": "anagram"}]}}
check("two readers and the clues' answers settle a grid", (two(jumbles)[0] or {}).get("2-down") == "TEA")
check("a square no answer vouches for stays open", "not settled" in two({k: v for k, v in jumbles.items() if k != "1-down"})[2])
check("an answer of other letters vouches for nothing",
      "not settled" in two({**jumbles, "2-down": {"from": "ATM", "steps": [{"op": "anagram"}]}})[2])
check("nor does one whose change may put any letter there",
      "not settled" in two({**jumbles, "2-down": {"from": "TEN", "steps": [{"op": "substitution"}]}})[2])
# A clue's word that only tools/data/lexicon_extra.tsv holds, with its dictionary, is a word; its near miss is none (Listener 4294).
colleges = {"id": "times-1", "number": 1, "date": "2000-01-01", "dimensions": {"cols": 6, "rows": 1},
            "entries": [entry(1, "across", 0, 0, "YEASTY", "")], "solutions": {"origin": "unsolved"}}


def agreed(word):
    return H.typed_answers(colleges, {r: sheet(["YEASTY"]) for r in "abc"}, "2000-01-02",
                           altered={"1-across": {"from": word, "steps": [{"op": "substitution"}]}})


with real_words():
    check("a word a dictionary attests in the list of extra words passes", agreed("YEASAY")[2] is None and agreed("YEASAY")[0]["1-across"] == "YEASTY")
    check("one letter off a word, in no list, is still refused", "no word, and one letter off one: 1-across" in (agreed("YEASPY")[2] or ""))
check("an answer with no steps files no alteration", altered({"1-down": {"from": "COW"}})[0] is None
      and "alteration" not in altered({"1-down": {"from": "COW"}})[1][1])
check("and is refused where the print enters another", "enters otherwise" in altered({"1-down": {"from": "OWC"}})[0])
shared = {**copy.deepcopy(barred["entries"][0]), "solution": "CATDOG", "annotation": {"spelling": "CAT"}}
for more, kept in (({"alsoClued": [{"text": "Other pet"}]}, True), ({}, False)):
    light = {**copy.deepcopy(shared), **more}
    H.alter({**barred, "entries": [light]}, {"1-across": "CATDOG"}, {"1-across": {"from": "TACGOD", "steps": [{"op": "anagram"}]}})
    check(f"a hint stays where a light has several clues: {kept}", ("annotation" in light) == kept)
counted = copy.deepcopy(barred)
counted["entries"][0]["clue"] = {"text": "Pet", "enumeration": "4"}
check("a count that is not the light's holds it", "counts 4 on a light of 3" in lined(own, *full, of=counted)[2])

# A light that runs from layer to layer (`cells`) lights its own squares; the blocks are the rest.
layers = {**copy.deepcopy(blank), "dimensions": {"cols": 5, "rows": 1}, "entries": [
    {**entry(1, "down", 0, 0, "", None), "length": 2, "cells": [{"x": 0, "y": 0}, {"x": 3, "y": 0}]},
    {**entry(2, "down", 1, 0, "", None), "length": 2, "cells": [{"x": 1, "y": 0}, {"x": 4, "y": 0}]}]}
check("a layered grid's blocks are what no light runs through", H.typed_grid(layers, sheet(("CA#OD",)))[1] is None)
check("and another block is refused", "row 1" in (H.typed_grid(layers, sheet(("CAT#D",)))[1] or ""))

# A square the setter leaves empty is typed as a block inside its lights, and the answers jump it (Listener 3129).
CROSS = "Two of the squares do not contribute letters to any of the answers. The solver should place the cross in the appropriate square."
gaps = {**copy.deepcopy(blank), "preamble": CROSS, "bars": ["...", "...", "..."], "dimensions": {"cols": 3, "rows": 3}, "entries": [
    entry(1, "across", 0, 0, "TEA", None), entry(4, "across", 0, 1, "TEA", None),
    entry(5, "across", 0, 2, "TEA", None)],
    "fullSquares": [{"x": 1, "y": 0, "empty": True}, {"x": 2, "y": 1, "empty": True}]}


def gapped(*rows, of=gaps):
    return H.typed_answers(of, dict(zip("abc", [sheet(rows)] * 3)), "2000-01-02", bars=of["bars"])


check("an answer jumps the square left empty", (gapped("O#N", "GOX", "TEA")[0] or {}).get("1-across") == "O//N")
check("and the one the solver's cross stands in", (gapped("O#N", "GOX", "TEA")[0] or {}).get("4-across") == "G/O/")
check("a letter typed there is refused", "listed as empty" in gapped("OWN", "GOX", "TEA")[2])
check("so is the cross where the page has none", "listed as empty" in gapped("O#N", "GOX", "TEA", of={**gaps, "preamble": CROSS.split(". ")[0]})[2])
check("a second cross is refused", "places one" in gapped("OXN", "GOX", "TEA")[2])
check("a block in a square not listed is refused", "a block typed in a light" in gapped("O#N", "GOX", "T#A")[2])

# Squares nobody can read, proved from the sums of their lights: WHOLES across, OAKEN down from its O
value = proved_squares.number
wide = {"sums": {"in": "letters", "words": "A=1, B=2 ... Y=25, Z=0"}, "entries": [entry(1, "across", 0, 0, "WHOLES", ""), entry(2, "down", 2, 0, "OAKEN", "")]}
seen = {**{(x, 0): ch for x, ch in enumerate("WHOLES")}, **{(2, y): ch for y, ch in enumerate("OAKEN")}}
over = proved_squares.spell(value("OAKEN") - value("BAD"))
good = {"2-down": {"is": f"BAD + {over}", "why": "BAD more"}}
wide["entries"][1]["clue"] = {"text": f"{over} more than bad."}


def prove(proofs, torn_=((2, 1),), said=("?", "?", "?"), of=wide):
    return proved_squares.proved(of, {c: ch for c, ch in seen.items() if c not in torn_}, {c: list(said) for c in torn_}, proofs)


def one(sum_):
    return {"2-down": {"is": sum_, "why": "as the clue says"}}


check("Z is nothing, and a number is spelled back", value("BZ") == 52 and proved_squares.spell(52) == "BZ")
check("a torn square is proved from its light's sum", prove(good) == ({(2, 1): "A"}, None))
check("one reader who typed another letter there counts against it, and four checks still do", prove(good, said=("?", "?", "Q"))[1] is None)
check("two readers who typed another letter refuse it", "two readers" in prove(good, said=("Q", "?", "Q"))[1])
check("a sum that denies a letter read is refused", "is read K" in prove(one(f"BAD + {over} + 26 ** 2"))[1])
check("a sum of another length is refused", "squares" in prove(one("BAD"))[1])
check("a sum that is no whole number is refused", "squares" in prove(one("OAKEN / 7919"))[1])
check("a sum that names a light not read whole is refused", "read whole" in prove(one("2-down"))[1])
check("a sum can name a light that is read", "is WHOLES" in prove(one("1-across"))[1] or "squares" in prove(one("1-across"))[1])
check("a figure the clue does not print is a choice, and a big one could be anything",
      "luck" in prove(one(str(value("OAKEN"))))[1])
check("too few letters read prove nothing", "luck" in prove(good, torn_=((2, 1), (2, 2), (2, 3), (2, 4)))[1])
silent = {**wide, "entries": [wide["entries"][0], {**wide["entries"][1], "clue": {"text": "How many?"}}]}
check("a word the clue does not print is a choice: two of them on four letters could be any two", "luck" in prove(good, of=silent)[1])
# Listener 287, 34 across, 34 down and 35 down: TAX, JET and BAD, and THESE less RUE, agreed on three wrong letters
torn = {"sums": wide["sums"], "entries": [
    {**entry(34, "across", 0, 0, "WOLX", ""), "clue": {"text": "Progression to infinity divided by 26."}},
    {**entry(34, "down", 0, 0, "WBA", ""), "clue": {"text": "Must 3 less by 82 to become very small."}},
    {**entry(35, "down", 2, 0, "LFX", ""), "clue": {"text": "Five-sixths is black enough, but the rest is absolutely bad."}}]}
seen287 = {(3, 0): "X", (0, 1): "B", (0, 2): "A", (2, 1): "F", (2, 2): "X"}
right = {"34-across": {"is": "(WORLD - END) / 26", "phrase": "WORLD WITHOUT END", "why": "x"},
         "34-down": {"is": "WAX + 3", "also": "WEE - 82", "why": "x"}, "35-down": {"is": "6 * BAD", "also": "JET * 6 / 5", "why": "x"}}


def prove287(**other):
    return proved_squares.proved(torn, seen287, {(x, 0): ["?"] * 3 for x in range(3)}, {**right, **{k.replace("_", "-"): {**v, "why": "x"} for k, v in other.items()}})


check("sums that say their numbers twice, and a stock phrase, prove what three letters check",
      prove287() == ({(0, 0): "W", (1, 0): "O", (2, 0): "L"}, None))
wrong = {"_".join(k.split("-")): v for k, v in {"34-across": {"is": "(THESE - RUE) / 26"}, "34-down": {"is": "TAX + 3"}, "35-down": {"is": "JET + BAD"}}.items()}
check("wrong sums that agree with one another are refused as luck", "luck" in prove287(**wrong)[1])
check("a sum of one unprinted word on three letters is not enough", "luck" in prove287(**{"34_down": {"is": "WAX + 3"}})[1])
check("a second sum must come to the same number", "second sum" in prove287(**{"34_down": {"is": "WAX + 3", "also": "WEE - 81"}})[1])
check("a second sum shares no word with the first", "second sum" in prove287(**{"34_down": {"is": "WAX + 3", "also": "WAX + 4 - 1"}})[1])
check("a second sum of figures alone is none", "second sum" in prove287(**{"34_down": {"is": "WAX + 3", "also": str(value("WBA"))}})[1])
check("a phrase says its part of the sum", "no part" in prove287(**{"34_across": {"is": "(WORLD - END) / 26", "phrase": "WORLD AND END"}})[1])
check("a product made to divide shows nothing by dividing", [proved_squares.shares(proved_squares.ast.parse(t, mode="eval").body)
                                                           for t in ("(BAD - A) / 7", "BAD / 7", "7 * BAD / 7", "BAD + 7")] == [7, 7, 1, 1])
check("a square no proof reaches is refused", "in no light" in prove(good, torn_=((2, 1), (4, 0)))[1])
check("a proof of a light with nothing torn is refused", "no light with a square" in prove(
    {**good, "1-across": {"is": "WHOLES", "why": "x"}})[1])
check("two proofs that differ on a square are refused", "by the proofs" in prove(
    {**good, "1-across": {"is": "WHQLES", "why": "x"}}, torn_=((2, 0), (2, 1)))[1])
check("a sum runs no code", "a sum holds" in prove(one("abs(OAKEN)"))[1])
check("a proof says how its clue gives it", "needs `is` and `why`" in prove({"2-down": {"is": "OAKEN"}})[1])
check("a puzzle in words has no sums to prove a letter", "not numbers" in prove(good, of={**wide, "sums": {}})[1])
marks = {**filed, "solutions": {"origin": "published", "proved": {"squares": [{"x": 0, "y": 0, "letter": "Q"}], "lights": good}}}
told = {**marks, "solutions": {"origin": "published", "proved": {"squares": [{"x": 0, "y": 0, "letter": filed["entries"][0]["solution"][0]}], "lights": good}}}
check("and one that does is no fault", not any("solutions.proved" in f for f in provenance.check(told)))
check("a square marked proved holds the answers' letter", any("solutions.proved" in f for f in provenance.check(marks)))

# --solutions: a "Yesterday's solution" grid with no number over it is the puzzle's of the day before, and no other's.
def printed(day="000102", heading="Yesterday's solution", agree="yes", third=None, of=None):
    d = Path(tempfile.mkdtemp())
    (d / "times-1.json").write_text(json.dumps(of or solved_tea))
    head = "picture\tpage_date\theading\tpuzzle\trows\tboth_readers_agree" + ("\tthird_rows" if third else "") + "\n"
    (d / "s.tsv").write_text(head + f"S1\t{day}\t{heading}\ttimes-1\tCAT/O#E/W#A\t{agree}" + (f"\t{third}" if third else "") + "\n")
    find, H.puzzle_paths.find = H.puzzle_paths.find, lambda pid: d / "times-1.json"
    try:
        pages, grids, refused = H.printed_list(d / "s.tsv")
        got = H.apply_grids(None, pages, typed=grids)
    finally:
        H.puzzle_paths.find = find
    return (refused + got["refused"])[0][1] if refused or got["refused"] else "filed"


solved_tea = copy.deepcopy(solved)
solved_tea["entries"][2]["solution"] = "TEA"
check("a typed solution of the day after files the puzzle of the day before", printed() == "filed")
check("a later day's is not its solution", "solution of the day before" in printed(day="000103"))
check("nor one under another heading", "heading" in printed(heading="Yesterday's quick"))
check("the heading may say cryptic, or English cryptic, as the Canberra Times did from 1992", [printed(heading=h) for h in
      ("Yesterday's cryptic", "Yesterday's English Cryptic", "Yesterday's cryptic solution", "Yesterday's solutions.")] == ["filed"] * 4)
check("the heading may say puzzle or crossword", [printed(heading=h) for h in
      ("Solution of yesterday's puzzle", "SOLUTION TO YESTERDAY'S CROSSWORD.")] == ["filed"] * 2)
check("but another day's solution is not it", "heading" in printed(heading="Solution of Saturday's puzzle"))
check("a two-digit year that would be after today is the century before's", printed(day="300102", of={**solved_tea, "date": "1930-01-01"}) == "filed")
check("a number typed as its caption prints it is that number, and any other stays as typed",
      [g["number"] for g in H.plain_numbers([{"number": n} for n in ("1,993", 1993, "1993", "19,93", "1,2")])] == ["1993", 1993, "1993", "19,93", "1,2"])
check("nor one the two readers typed apart", "do not agree" in printed(agree="no"))
bare_tea = copy.deepcopy(solved_tea)
bare_tea["solutions"] = {"origin": "unsolved"}
for e in bare_tea["entries"]:
    e["solution"] = None
check("two readings and no solve file nothing", "not settled" in printed(of=bare_tea))
check("third_rows is the third reading that files it", printed(of=bare_tea, third="CAT/O#E/W#A") == "filed")
check("and a letter it reads otherwise is not settled", "not settled" in printed(of=bare_tea, third="CAT/O#E/W#N"))

lined = {"entries": [{"number": 1, "direction": "across", "solution": "ISED", "clue": {"lines": [1]}}],
         "offGrid": [{"clue": {"text": "x"}, "solution": "ISED", "annotation": {}}]}
H.follow_lines(lined, {"1-across": "ISED"})
check("a clue line keeps its hint while its light's word stands", "annotation" in lined["offGrid"][0])
lined["entries"][0]["solution"] = "IZED"
H.follow_lines(lined, {"1-across": "ISED"})
check("and takes the light's new word without the old one's hint", lined["offGrid"][0] == {"clue": {"text": "x"}, "solution": "IZED"})

# A printed solution shows the letters round each number and not where an answer starts: --lines gives the answers (Listener 4204).
def ring(number, x, y):
    at = [{"x": u, "y": v} for u, v in H.ring_lights.ring(x, y)]
    return {"number": number, "direction": "across", "position": dict(at[0]), "length": 8, "cells": at, "clue": {"text": "A clue"}}


RINGED = {"id": "times-1", "number": 1, "title": "Rings", "date": "2000-01-01", "dimensions": {"cols": 5, "rows": 5}, "lightPaths": "line",
          "startHidden": True, "squareLabels": [[""] * 5, ["", "1", "", "2", ""], [""] * 5, ["", "3", "", "", ""], [""] * 5],
          "entries": [ring(1, 1, 1), ring(2, 3, 1), ring(3, 1, 3)], "solutions": {"origin": "unsolved"}}
ROUND_THEM = {"1-across": "FGHABCDE", "2-across": "EDCPQRST", "3-across": "GFEUVWXY"}


def rings(lines, rows=("ABCPQ", "H#D#R", "GFETS", "Y#U##", "XWV##"), put=None):
    """What apply_grids says of RINGED's printed solution with the answers `lines`."""
    d = Path(tempfile.mkdtemp())
    (d / "times-1.json").write_text(json.dumps(RINGED))
    find, H.puzzle_paths.find = H.puzzle_paths.find, lambda pid: d / "times-1.json"
    writer, H.write_puzzle_file = H.write_puzzle_file, lambda path, puzzle: put.update(puzzle)
    try:
        got = H.apply_grids(None, [("times-1", "2000-01-02", "https://x.org/")], put is not None, lines_of=lines and {"1": lines},
                            typed={"times-1": {r: [{**sheet(rows)[0]}] for r in "abc"}})
    finally:
        H.puzzle_paths.find, H.write_puzzle_file = find, writer
    return got["refused"][0][1] if got["refused"] else "filed"


held = {}
check("answers that go round their numbers are filed off a printed solution", rings(ROUND_THEM, put=held) == "filed")
check("each as it is read, its squares in that order", [e["solution"] for e in held.get("entries", [])] == list(ROUND_THEM.values())
      and held["entries"][1]["cells"][:3] == [{"x": 2, "y": 2}, {"x": 2, "y": 1}, {"x": 2, "y": 0}])
check("a print of rings alone says no answer", "does not show where an answer starts" in rings(None))
check("nor do answers of some of the lights", "does not show where an answer starts" in rings({"1-across": "FGHABCDE"}))
check("answers that do not fit together are refused", "no way of turning" in rings({**ROUND_THEM, "2-across": "EDXPQRST"}))
check("so is one the print reads otherwise", "2-across EDCPQRSZ, given as EDCPQRST" in rings(
    ROUND_THEM, rows=("ABCPQ", "H#D#R", "GFEZS", "Y#U##", "XWV##")))

# Squares the print covers because two answers clash there (Listener 4294): CAT across and SON down meet in one
covered = {"id": "times-1", "number": 1, "title": "Towns", "date": "2000-01-01", "dimensions": {"cols": 3, "rows": 3}, "preamble": "Answers clash in the one cell.",
           "preambleGrants": [{"grants": ["fullSquares"], "count": 1, "words": "the one cell where answers clash"}],
           "entries": [{**entry(1, "across", 0, 0, "CAT", ""), "clue": {"text": "A pet"}}, {**entry(2, "down", 2, 0, "SON", ""), "clue": {"text": "A boy"}}],
           "solutions": {"origin": "unsolved"}}
CLASHING = {"1-across": {"is": "CAT", "why": "a pet"}, "2-down": {"is": "SON", "why": "a boy"}}


def clash(proofs=(), said="???", of=covered, drop=()):
    return proved_squares.clashes(of, {(0, 0): "C", (1, 0): "A", (2, 1): "O", (2, 2): "N"}, {(2, 0): list(said)},
                                  {k: v for k, v in {**CLASHING, **dict(proofs)}.items() if k not in drop})


check("a covered square takes the letters of its two answers, across first", clash() == ({(2, 0): "TS"}, {"1-across": "CAT", "2-down": "SON"}, None))
check("a square one reader read is not covered", "read by one reader" in clash(said="??T")[2])
check("as many squares are covered as the preamble says", "1 squares are covered" in clash(of={**covered, "preambleGrants": [{**covered["preambleGrants"][0], "count": 2}]})[2])
check("a grant that says nothing of a clash is none", proved_squares.clashing({"preambleGrants": [{"grants": ["fullSquares"], "count": 1, "words": "one full cell"}]}) is None)
check("each light through it needs a proof", "of no other: 2-down" in clash(drop=("2-down",))[2])
check("a proof says why", "and `why`" in clash({"2-down": {"is": "SON", "why": " "}})[2])
check("a proof fills its light", "has 3 squares" in clash({"2-down": {"is": "SONS", "why": "x"}})[2])
check("a proof keeps to the letters read", "is read N" in clash({"2-down": {"is": "SOB", "why": "x"}})[2])
check("answers that agree do not clash", "no two answers clash at row 1 column 3" in clash({"2-down": {"is": "TON", "why": "x"}})[2])


def clash_filed(rows, put):
    """What apply_grids says of `covered`'s printed solution `rows`, the filed puzzle in `put`."""
    d = Path(tempfile.mkdtemp())
    (d / "times-1.json").write_text(json.dumps(covered))
    find, H.puzzle_paths.find = H.puzzle_paths.find, lambda pid: d / "times-1.json"
    writer, H.write_puzzle_file = H.write_puzzle_file, lambda path, puzzle: put.update(puzzle)
    try:
        got = H.apply_grids(None, [("times-1", "2000-01-02", "https://x.org/")], True, proofs_of={"1": CLASHING},
                            typed={"times-1": {r: [{**sheet(rows)[0]}] for r in "abc"}})
    finally:
        H.puzzle_paths.find, H.write_puzzle_file = find, writer
    return got["refused"][0][1] if got["refused"] else "filed"


towns = {}
check("answers that clash in a covered square are filed", clash_filed(("CA?", "##O", "##N"), towns) == "filed")
check("both letters are in the square", towns.get("fullSquares") == [{"x": 2, "y": 0, "holds": "TS"}])
check("each answer keeps its own", [e["solution"] for e in towns.get("entries", [])] == ["CAT", "SON"])
check("the file says the print does not show them", (towns.get("solutions", {}).get("proved") or {}).get("squares") == [{"x": 2, "y": 0, "letter": "TS"}])
check("and nothing in its evidence is at odds", not any("proved" in f for f in provenance.check(towns)))

# One square of the print its readers cannot agree on, settled by a light's own clue: ERIC across, C or G, and CAT down from it
SAID = "Cold anger makes him turn tail"
torn_print = {"id": "times-1", "number": 1, "date": "2000-01-01", "dimensions": {"cols": 4, "rows": 3}, "solutions": {"origin": "unsolved"}, "source": puzzle()["source"],
              "entries": [{**entry(1, "across", 0, 0, "ERIC", ""), "clue": {"text": SAID, "enumeration": "4"}},
                          {**entry(2, "down", 3, 0, "CAT", ""), "clue": {"text": "A pet", "enumeration": "3"}}]}
IRE = {"definitions": [{"text": "him", "at": 17, "note": "the clue says only that a male is wanted"}], "wordplay": {
    "op": "reversal", "indicators": [{"text": "turn tail", "at": 21, "note": "to turn tail is to face the other way"}],
    "parts": [{"op": "charade", "parts": [{"words": "Cold", "at": 0, "gives": "C", "note": "C is the abbreviation for cold, as on a tap"},
                                          {"words": "anger", "at": 5, "gives": "IRE", "note": "ire is anger"}]}]}}
OPEN = {"row": 1, "column": 4, "letter": "C", "light": "1-across", "by": "m", "annotation": IRE, "why": "the tail of the letter is faint",
        "readings": [{"by": "d", "letter": "G", "alternative": "C"}]}


def disputed(said="CGG", put=None, row2="###A", **other):
    """What apply_grids says of `torn_print`'s solution with each reader's letter of `said` in its last square, settled by OPEN with `other`."""
    d = Path(tempfile.mkdtemp())
    (d / "times-1.json").write_text(json.dumps(torn_print))
    find, H.puzzle_paths.find = H.puzzle_paths.find, lambda pid: d / "times-1.json"
    writer, H.write_puzzle_file = H.write_puzzle_file, lambda path, puzzle: (put if put is not None else {}).update(puzzle)
    try:
        got = H.apply_grids(None, [("times-1", "2000-01-02", "https://x.org/")], True, disputed_of={"1": {**OPEN, **other}} if other != {"none": 1} else None,
                            typed={"times-1": {r: [{**sheet(("ERI" + ch, row2, "###T"))[0]}] for r, ch in zip("abc", said)}})
    finally:
        H.puzzle_paths.find, H.write_puzzle_file = find, writer
    return got["refused"][0][1] if got["refused"] else "filed"


eric = {}
check("a square the readers leave open files nothing by itself", disputed(none=1) != "filed")
check("a light's own clue settles it", disputed(put=eric) == "filed" and [e["solution"] for e in eric["entries"]] == ["ERIC", "CAT"])
torn_marks = eric.get("solutions") or {}
check("the file keeps each reading with its reader", [(r["by"], r["letter"], r["of"]) for r in (torn_marks.get("disputed") or {}).get("readings", [])]
      == [("d", "G", "square"), ("a", "C", "grid"), ("b", "G", "grid"), ("c", "G", "grid")])
check("and marks each light through the square as worked out", torn_marks.get("workedOut") == {"1-across": "m", "2-down": "m"})
check("which its evidence bears out", not any("disputed" in f or "workedOut" in f for f in provenance.check(eric, apply_solution.hint_proves)))
unasked = [f for f in provenance.check(eric) if "disputed" in f]
check("and which nobody takes without its proof", len(unasked) == 1 and "was not asked" in unasked[0])
check("nor as unchanged where the annotation is another", not set(unasked) & {f for f in provenance.check(
    {**eric, "solutions": {**torn_marks, "disputed": {**torn_marks["disputed"], "annotation": {}}}}) if "disputed" in f})
check("a letter no reader gave is refused", "no reader read C" in disputed("GGO", readings=[]))
check("one named only as an alternative is no reading", "no reader read C" in disputed("GGO"))
check("a square the count settles is not in dispute", "leave none" in disputed("CCC", readings=[]))
check("a second open square is refused", "leave" in disputed(row2="###?"))
check("another square than the open one is refused", "leave" in disputed(column=3))
with real_words():
    check("a letter that makes no word is refused", "1-across ERIG" in disputed(letter="G"))
check("a light whose clue says nothing of the letter is refused", "does not prove CAT" in disputed(light="2-down"))
cire = copy.deepcopy(IRE)
cire["wordplay"]["parts"][0]["parts"][1]["gives"] = "IRA"
check("so is an annotation that does not spell the answer", "does not prove ERIC" in disputed(annotation=cire))
check("a light elsewhere is refused", "does not pass" in disputed(light="9-down"))
check("a reading that makes a word too is refused", "EPIC stands too" in (disputed_square.fault(
    eric, {**torn_marks["disputed"], "x": 1, "letter": "R", "readings": [{"by": "a", "letter": "R"}, {"by": "b", "letter": "P"}]}, apply_solution.hint_proves) or ""))
for what, change in (("an answer altered in the square", lambda p: p["entries"][0].update(solution="ERIG")),
                     ("a light not marked", lambda p: p["solutions"]["workedOut"].pop("2-down")),
                     ("a letter altered in the record", lambda p: p["solutions"]["disputed"].update(letter="G")),
                     ("readings that agree", lambda p: [r.update(letter="C") for r in p["solutions"]["disputed"]["readings"]])):
    bad = copy.deepcopy(eric)
    change(bad)
    check(f"{what} is a fault", any("disputed" in f for f in provenance.check(bad, apply_solution.hint_proves)))

# Every light read off the print settles a write-up's or a model's file as published, through apply.
def settled(solutions, lines, **change):
    held = {**puzzle(), "solutions": solutions, **change}
    held["entries"][2]["solution"] = "TEA"
    out = []
    with mock.patch.object(H.puzzle_paths, "find", lambda pid: Path("times-1.json")), \
            mock.patch.object(H, "read_puzzle_file", lambda path: copy.deepcopy(held)), \
            mock.patch.object(H, "write_puzzle_file", lambda path, p: out.append(p)):
        got = H.apply(H.parse(lines), write=True, replace=True)
    return got["refused"] or out[0]["solutions"]


every = "times-1 1A CAT\ntimes-1 1D COW\ntimes-1 2D TEA"
blogged = {"origin": "writeup", "blog": "fifteensquared", "url": "https://x.test/a", "date": "2000-01-02", "check": "2 of 3 entries"}
got = settled(blogged, every)
check("a write-up's file every light of which is read off the print is published", got.get("origin") == "published"
      and set(got) == {"origin", "hand"} and len(got["hand"]) == 3)
got = settled(blogged, "times-1 1A CAT\ntimes-1 1D COW")
check("one light still the write-up's keeps it a write-up's", got.get("origin") == "writeup" and got.get("url") == "https://x.test/a")
got = settled({"origin": "model", "model": "m", "date": "2000-01-02", "check": "3 entries"}, every)
check("so a model's file, remembering it was one", got.get("origin") == "published" and got.get("previousOrigin") == "model"
      and set(got) == {"origin", "previousOrigin", "hand"})

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
