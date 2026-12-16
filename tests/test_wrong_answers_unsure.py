#!/usr/bin/env python3
# Answers a solution grid does not support are not filed: a heading's number is held to the edition's date
# (fa.dated_titles), a grid read unsure of its blocks that took few lights is refused (fa.few_unsure), and a whole grid
# is not outvoted by the few held answers of another (fa.held_outvoted, fa.clear_outvoted).
#
#     python3 tests/test_wrong_answers_unsure.py
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa

D = datetime.date.fromisoformat
fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


# few_unsure: a grid of 10 lights (lights stubbed, the real one reads the grid's blocks)
real_lights = fa.trove_solution_ocr.lights
fa.trove_solution_ocr.lights = lambda grid: {(i, "across"): [(i, 0)] for i in range(10)}
two = {"1-across": "MELEE", "2-across": "VAGABOND"}
six = {f"{i}-across": "WORD" for i in range(6)}
check("2 of 10 lights at 0.858 refused", ({}, "its blocks are not the puzzle's"),
      (lambda r: (r[0], r[1].get("refused")))(fa.few_unsure(two, {"blocks": 0.858}, [])))
check("the refusal keeps the count", 2, fa.few_unsure(two, {"blocks": 0.858}, [])[1].get("fewUnsure"))
check("6 of 10 at 0.867 stands", six, fa.few_unsure(six, {"blocks": 0.867}, [])[0])
check("2 of 10 at 0.99 (sure blocks) stands", two, fa.few_unsure(two, {"blocks": 0.99}, [])[0])
check("2 of 10 with no blocks stands", two, fa.few_unsure(two, {}, [])[0])
twin = {"1-across": "JUNO", "2-across": "COON", "3-across": "COON"}
check("3 of 10 repeating one word at 0.99 refused", {}, fa.few_unsure(twin, {"blocks": 0.99}, [])[0])
check("3 of 10 distinct words at 0.99 stand", {**twin, "3-across": "ONUS"},
      fa.few_unsure({**twin, "3-across": "ONUS"}, {"blocks": 0.99}, [])[0])
check("an empty reading stays empty", {}, fa.few_unsure({}, {"blocks": 0.5}, [])[0])
check("a refused reading is untouched", {"refused": "x", "blocks": 0.5},
      fa.few_unsure({"1-across": "A"}, {"refused": "x", "blocks": 0.5}, [])[1])
fa.trove_solution_ocr.lights = real_lights

# held_outvoted: 26 of 28 lights read, the held file answers 6 of them (or nearly all)
entries = [{"x": i} for i in range(28)]
read = {str(i): "W" for i in range(26)}
check("6 held answers cannot outvote a grid of 26", True, fa.held_outvoted(entries, read, [str(i) for i in range(6)]))
check("24 held answers of 26 can", False, fa.held_outvoted(entries, read, [str(i) for i in range(24)]))
check("a short reading is no grid", False, fa.held_outvoted(entries, {str(i): "W" for i in range(5)}, ["0", "1"]))

# wrong_grid: the two held strays no longer refuse a whole grid; a held file answered on most lights still does
fa.clue_answer_fit.answers_misfit = lambda pairs: None
fa.held_file = lambda series, n: None
fa.foreign_owner = lambda entries, read, series, number: None
ents = [{"number": i, "direction": "across", "position": {"x": 0, "y": i}, "length": 5, "clue": {"enumeration": "5"},
         "solution": ("ABCDE" if i <= 2 else None)} for i in range(1, 29)]
grid_read = {f"{i}-across": "FGHIJ" for i in range(1, 27)}
check("a grid of 26 stands against 2 held strays", None, fa.wrong_grid(ents, grid_read, "telegraph", 22780))
full = [{**e, "solution": "ABCDE"} for e in ents]
check("a grid contradicting a fully held file is refused", True, bool(fa.wrong_grid(full, grid_read, "telegraph", 22780)))

# clear_outvoted blanks the stray held answers (not a hand-read light) of a file this tool filed
old = {"id": "telegraph-22780", "source": {"acquiredBy": fa.TOOL}, "solutions": {"origin": "published"},
       "entries": [dict(e) for e in ents]}
new = {"entries": [{**e, "solution": grid_read.get(f"{e['number']}-across")} for e in ents]}
check("the strays are blanked", ["1-across", "2-across"], fa.clear_outvoted(old, new, {}))
check("the held answers are gone", [None, None], [e["solution"] for e in old["entries"][:2]])
old2 = {"id": "telegraph-22780", "source": {"acquiredBy": "someone else"}, "entries": [dict(e) for e in ents]}
check("another tool's file is left whole", [], fa.clear_outvoted(old2, new, {}))
check("a refused wrong grid clears nothing", [], fa.clear_outvoted({**old, "entries": [dict(e) for e in ents]}, new, {"wrongGrid": "x"}))

# dated_titles / telegraph_vetted / ft_vetted: the heading is misread with its title (6 read 8)
held = {22760: D("1999-03-22"), 22762: D("1999-03-24")}
found = {"date": "1999-03-23", "puzzles": [{"number": 22781}], "solutions": [{"number": 22780}]}
check("a misread title anchors nothing, the date's number does", [22761], fa.dated_titles(found, [22781], held))
check("a title the date agrees with stands", [22761, 22761], fa.dated_titles(found, [22761], held))
check("no held neighbours: the titles as they are", [22781], fa.dated_titles(found, [22781], {}))
check("held None: the titles as they are", [22781], fa.dated_titles(found, [22781], None))
check("without the date the misread pair vets itself", [22780], [s["number"] for s in fa.telegraph_vetted(found)])
check("with it the heading is mended to the printed 22,760", [22760], [s["number"] for s in fa.telegraph_vetted(found, held)])
fheld = {13282: D("2010-01-14"), 13284: D("2010-01-16")}
ff = {"date": "2010-01-15", "puzzles": [{"number": 13263}], "solutions": [{"number": 13263}]}
check("FT: a heading misread with its title is dropped by the date", [], fa.ft_vetted(ff, fheld))
check("FT without held neighbours: as before", [13263], [s["number"] for s in fa.ft_vetted(ff)])
# telegraph-22835 (1999-06-17): 1999-10-13's page prints "Solution to No. 22,935" under its own title 22,936; the scan read the
# heading 22,835, so 22,835 took 7 answers of 22,935's grid (CURTAIN for SEAPORT at 9-across) and its own right grid
# (32 of 32 lights, read from 06-18's page) was refused as "other words than 7 held answers".
oct13 = {"date": "1999-10-13", "puzzles": [{"number": 22936}], "solutions": [{"number": 22835}]}
oheld = {22935: D("1999-10-12"), 22937: D("1999-10-14")}
check("a heading read 22,835 under title 22,936 is the printed 22,935 (dated)", [22935],
      [s["number"] for s in fa.telegraph_vetted(oct13, oheld)])
check("a heading read 22,835 under title 22,936 is the printed 22,935 (no neighbours)", [22935],
      [s["number"] for s in fa.telegraph_vetted(oct13)])
seven = {"2-down": "PARTIAL", "7-down": "AMATEUR", "9-across": "CURTAIN", "10-across": "COLLATE", "20-down": "RIOTACT",
         "25-across": "OLIVINE", "26-across": "TRAVAIL"}
right = {"2-down": "MEANDER", "7-down": "CHIMERA", "9-across": "SEAPORT", "10-across": "RESPITE", "20-down": "ORATORY",
         "25-across": "DRAUGHT", "26-across": "BLOWOUT"}
filler = {f"{100 + i}-down": "WORD" for i in range(25)}
lights = [(k, v) for k, v in {**right, **filler}.items()]
ents35 = [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "position": {"x": 0, "y": 40 + i}, "length": 7,
           "clue": {"enumeration": "7"}, "solution": seven.get(k)} for i, (k, _) in enumerate(lights)]
read35 = {k: v for k, v in lights}
check("22,835's own 32-light grid is not refused for the 7 stranger answers held", None,
      fa.wrong_grid(ents35, read35, "telegraph", 22835))
old35 = {"id": "telegraph-22835", "source": {"acquiredBy": fa.TOOL}, "solutions": {"origin": "published"},
         "entries": [dict(e) for e in ents35]}
new35 = {"entries": [{**e, "solution": read35[f"{e['number']}-{e['direction']}"]} for e in ents35]}
check("the 7 stranger answers are blanked for it", sorted(seven), fa.clear_outvoted(old35, new35, {}))
sys.exit(1 if fails else 0)
