#!/usr/bin/env python3
# Is a newspaper's lettered jigsaw, held with the blank grid it printed, filed
# on that grid, and refused when its answers fit two ways or not at all?
#
#     python3 tests/test_printed_jigsaw.py
#
# A planted 7x5 jigsaw: six answers for seven lights, one of them ten letters
# (linked across two downs), two clues under one letter. Then a grid that reads
# the same with across and down swapped, where the mirror fill is no ambiguity.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import apply_solution
import puzzle_integrity
import source_rows
import clue_text
import clues_only
import puzzle_schema
import reopen_answers
from groups import entry_id

fails = []
GRID = [".......", ".#.#.#.", ".......", ".#.#.#.", "......."]
ANSWERS = ["ABCDEFG", "HIJKLMN", "OPQRSTU", "EXLBS", "GYNCU", "AVHZOCWJAQ"]
LABELS = "AHOEGA"


def held(grid, answers, labels, **drawn):
    meta = {"id": "cryptic-13013", "number": 13013, "series": "cryptic", "name": "Guardian cryptic crossword No 13,013", "date": "1971-07-20",
            "source": {"url": "https://archive.org/details/x/page/n1/mode/1up"}}
    # Each its own words: a reopened jigsaw's clues are found by them.
    clues = [(f"({label}) Planted clue for the {nth} answer", str(len(a)))
             for label, nth, a in zip(labels, ("first", "second", "third", "fourth", "fifth", "sixth", "seventh",
                                               "eighth", "ninth", "tenth"), answers)]
    return clues_only.from_jigsaw(meta, clues, "Fit the answers in wherever they will go.",
                                  "tools/file_archive_org_puzzles.py", grid, **drawn)


record, problems = held(GRID, ANSWERS, LABELS)
if problems or puzzle_schema.validate_clues_only(record):
    fails.append(f"the held record is refused: {problems or puzzle_schema.validate_clues_only(record)}")
if not (clues_only.cold_solvable(record) and clues_only.from_the_record(record)):
    fails.append("no solve queue, or no cloud run, takes a held printed jigsaw")
if clues_only.builder({k: v for k, v in record.items() if k != "grid"}):
    fails.append("a printed jigsaw with no grid on its record has a builder")
with tempfile.TemporaryDirectory() as scratch:
    clues_only.write(record, Path(scratch))

fill = {"unplaced": [{"answer": a, "definition": "Planted clue"} for a in ANSWERS]}
puzzle, by_id, problems = apply_solution.promote_clues_only(record, fill)
if problems:
    fails.append(f"the planted jigsaw was refused: {problems}")
else:
    at = {entry_id(e): e for e in puzzle["entries"]}
    want = {"1-across": "ABCDEFG", "5-across": "HIJKLMN", "6-across": "OPQRSTU",
            "1-down": "AVHZO", "2-down": "CWJAQ", "3-down": "EXLBS",
            "4-down": "GYNCU"}
    got = {i: (v["answer"] if isinstance(v, dict) else v) for i, v in by_id.items()}
    if set(got) != set(at) or len(at) != 7 or any(got.get(i) != a for i, a in want.items()):
        fails.append(f"the answers were placed as {got}")
    elif at["1-down"].get("group") != ["1-down", "2-down"] or at["2-down"]["clue"]["text"] != "See 1":
        fails.append(f"the linked answer is not one group on its leader: {at['1-down']} {at['2-down']}")
    if any("alteration" in e for e in puzzle["entries"]):
        fails.append("a linked answer's second light was read as an alteration")
    if puzzle.get("cluesUnplaced") is not True or not puzzle.get("preamble") \
            or not at["1-across"]["clue"]["text"].startswith("(A) "):
        fails.append("the filed jigsaw lost its flag, preamble or clue label")
    if refused := apply_solution.check_definitions(puzzle, {i: "Planted clue" for i in at if i != "2-down"}):
        fails.append(f"a definition straight after the label was refused: {refused}")

# A run's jigsaw sent back to be solved again is rebuilt off its record and written (reopen_answers).
ran = {**puzzle, "entries": [{**e, "solution": got[entry_id(e)]} for e in puzzle["entries"]]}
again = reopen_answers.promoted(record, ran)
if extra := [p for p in puzzle_schema.validate(again) if "is not in the schema" in str(p)]:
    fails.append(f"a reopened jigsaw cannot be written: {extra}")
if [entry_id(e) for e in again["entries"]] != [entry_id(e) for e in puzzle["entries"]]:
    fails.append("a reopened jigsaw was rebuilt with other lights")

# A barred diagram, "r" a bar right of its cell, is fitted by its bars and kept as the puzzle's.
BARS = ["..r..", ".....", ".....", "....."]
BARRED = ["ABC", "DE", "FGHIJ", "KLMNO", "PQRST", "AFKP", "BGLQ", "CHMR", "DINS", "EJOT"]
barred, problems = held(None, BARRED, "ABCDEFGHIJ", bars=BARS)
barred["source"]["acquiredBy"] = "tools/andlit_azed.py"
if problems := problems or puzzle_schema.validate_clues_only(barred):
    fails.append(f"a barred jigsaw's record is refused: {problems}")
puzzle, _, problems = apply_solution.promote_clues_only(barred, {"unplaced": BARRED})
if problems or puzzle.get("bars") != BARS or len(puzzle["entries"]) != 10:
    fails.append(f"a barred jigsaw was not placed on its bars: {problems}")

wrong = {"unplaced": ["ZBCDEFG", *ANSWERS[1:]]}
if not apply_solution.promote_clues_only(record, wrong)[2]:
    fails.append("a wrong answer was placed")

# "6 and 6" over two six-cell lights of a grid whose longest light, thirteen, could hold all twelve.
parted = ["......#......", ".############", "............."]
three = ["ABCDEFGHIJKL", "MNOPQRSTUVWXY", "AZM"]
record3, _ = held(parted, three, "AMA")
record3["clues"]["unplaced"][0]["clue"]["enumeration"] = "6 and 6"
entries, _, problems = clues_only.fit_jigsaw(record3, {"unplaced": three})
if problems or sorted(e["length"] for e in entries or []) != [3, 6, 6, 13]:
    fails.append(f"a two-part count was not cut over its two lights: {problems or entries}")
# A count of one part covers two lights too when the printed grid has no other fill (cryptic-20752's "8" over two
# fours): the whole answers do not fit, and exactly one cut does.
record3["clues"]["unplaced"][0]["clue"]["enumeration"] = "12"
entries, _, problems = clues_only.fit_jigsaw(record3, {"unplaced": three})
if problems or sorted(e["length"] for e in entries or []) != [3, 6, 6, 13]:
    fails.append(f"a one-part count the grid puts over two lights was not cut: {problems or entries}")

# One answer under two letters keeps both in its label, "(A,J) ", and neither is part of its definition.
for said, left in (("(A) A is for planted clue", "planted clue"), ("(J,W) JW is for planted clue", "planted clue"),
                   ("(A) A planted clue", "A planted clue"), ("(A) Planted A is for clue", "Planted A is for clue")):
    if apply_solution.LINKED_PREFIX.sub("", said) != left:
        fails.append(f"the label of {said!r} is not all of it, or too much")
if clue_text.LETTER_LABEL.sub("", "(A,J) Planted clue") != "Planted clue":
    fails.append("a two-letter label is read as part of the clue")

# A misprinted count: nothing fills a count's length in the grid, so the one clue whose count is wrong is placed by
# the lights left over and their crossings. Every clue takes one light here: a linked answer proves no misprint.
counts = lambda rec, at, n: rec["clues"]["unplaced"][at].update(length=n, clue={**rec["clues"]["unplaced"][at]["clue"], "enumeration": str(n)})
SINGLE = [*ANSWERS[:5], "AVHZO", "CWJAQ"]
misprinted, _ = held(GRID, SINGLE, "AHOEGAC")
counts(misprinted, 0, 6)
puzzle, _, problems = apply_solution.promote_clues_only(
    misprinted, {"unplaced": [{"answer": a, "definition": "Planted clue"} for a in SINGLE]})
if problems or clues_only.misprinted_counts(misprinted) != 1:
    fails.append(f"a count the grid proves misprinted refused its jigsaw: {problems}")
else:
    ran = {**puzzle, "entries": [{**e, "solution": want[entry_id(e)]} for e in puzzle["entries"]]}
    if source_rows.jigsaw_misprints(ran) != {"1-across"}:
        fails.append(f"the filed puzzle does not excuse its misprinted light alone: {source_rows.jigsaw_misprints(ran)}")
    flags = []
    puzzle_integrity.check_length(ran, ran["entries"], flags)
    if any("1-across" in str(f) for f in flags):
        fails.append(f"the integrity check refuses the misprinted count: {flags}")
# Counts that match the grid excuse no answer of another length, and one misprint does not excuse two.
if not clues_only.fit_jigsaw(record, {"unplaced": ["ABCDEF", *ANSWERS[1:]]})[2]:
    fails.append("an answer of the wrong length was placed where the counts match the grid")
if not clues_only.fit_jigsaw(misprinted, {"unplaced": [SINGLE[0], "HIJKLM", *SINGLE[2:]]})[2]:
    fails.append("two answers disagreeing with their counts passed on one misprint")

# A grid that reads the same across and down swapped: a fill and its mirror are one, filed the alphabetical way and
# marked; a second pair of fills (FGHIJ and KLMNO swapped with their crossing words) is still refused.
square = [".....", ".#.#.", ".....", ".#.#.", "....."]
both = ["ABCDE", "FGHIJ", "KLMNO", "APFQK", "CRHSM", "ETJUO"]
for order in (both, both[3:] + both[:3]):
    record2, _ = held(square, order, "AFKACE")
    puzzle, _, problems = apply_solution.promote_clues_only(record2, {"unplaced": order})
    across = {entry_id(e): e for e in puzzle["entries"]} if puzzle else {}
    entries = clues_only.fit_jigsaw(record2, {"unplaced": order})[2]
    if problems or entries or puzzle.get("mirrorFill") is not True \
            or clues_only.fit_jigsaw(record2, {"unplaced": order})[1]["1-across"][1] != "ABCDE":
        fails.append(f"a fill and its mirror were not filed one way and marked: {problems or across}")
# Two across answers with the same crossed letters change places: four fills on the square, two on the other grid.
for grid, words in ((square, ["ABCDE", "AXCYE", "KLMNO", "APAQK", "CRCSM", "ETEUO"]),
                    (GRID, ["ABCDEFG", "AXCYEZG", "OPQRSTU", "AVAHO", "CWCLQ", "EXEBS", "GYGCU"])):
    if not clues_only.fit_jigsaw(held(grid, words, "ABCDEFG")[0], {"unplaced": words})[2]:
        fails.append(f"answers with fills that are not each other's mirror were placed: {words}")

# With no printed grid (book-2060): one clue answered by PROPHET and PROFIT, "(7 and 6)", takes two lights when its
# thirteen letters fit no grid whole, and only where its count parts.
BOOK = """ACUTELY BUILTH CHANEL DECEMBER ETRUSCAN FIJIAN GLUTEN HEATHEN IDYLLIC JEANS KELSON LIONCUB METHANE
         NEAREST ORPEN PROPHETPROFIT QUAINTER REFUGEE STRAIT STRAIGHT TRIUMVIRI ULIGINOUS VALIUM WOODEN
         XERORADIOGRAPHY YESTER ZOOPHYTOLOGICAL""".split()
bare = {"dimensions": {"cols": 15, "rows": 15}, "clues": {"unplaced": [
    {"clue": {"text": f"Planted {n}", "enumeration": "7,6" if w == "PROPHETPROFIT" else str(len(w))}, "length": len(w)}
    for n, w in enumerate(BOOK)]}}
entries, parts, problems = clues_only.fit_jigsaw(bare, {"unplaced": BOOK})
if problems or sorted(w for n, w in parts.values() if BOOK[n] == "PROPHETPROFIT") != ["PROFIT", "PROPHET"] \
        or len(entries) != len(BOOK) + 1:
    fails.append(f"a clue's two answers did not take two lights: {problems or parts}")

# A square that holds several letters is marked by the slashes of the fill, and the counts over their squares prove it
# (Chambers Araucaria 2, 83: BALDERDASH in seven squares).
CUT = ["A/DASH/C/D/E/F/G", "H/DASH/J/K/L/M/N", *ANSWERS[2:]]
record, problems = held(GRID, [w.replace("/", "") for w in CUT], LABELS)
puzzle, by_id, more = apply_solution.promote_clues_only(record, {"unplaced": [{"answer": a} for a in CUT]})
if problems or more or puzzle["preambleGrants"] != [
        {"grants": ["fullSquares"], "why": "counts", "lights": {"1-across": 10, "5-across": 10}}] \
        or by_id["1-across"]["answer"] != CUT[0] or puzzle["entries"][0]["clue"].get("enumeration") != "10":
    fails.append(f"squares of several letters in a jigsaw: {problems or more or puzzle.get('preambleGrants')}")
CUT[0] = "AB/DASH/C/D/E/F/G"
if not apply_solution.promote_clues_only(record, {"unplaced": [{"answer": a} for a in CUT]})[2]:
    fails.append("a cut answer longer than its count was taken")

if fails:
    print("FAIL test_printed_jigsaw:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("ok test_printed_jigsaw: the planted jigsaw placed on its printed grid; ambiguous and wrong refused")
