#!/usr/bin/env python3
# A clue whose whole printed text only points at the preamble ("See preamble") is hinted by what the preamble says: it may
# be definedByPreamble with no grant and no wordplay. Every other clue is as strict as before.
#
#     python3 tests/test_pointer_clue.py
import _path  # puts tools/ on sys.path
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy

import annotate_check as AC
import annotate_rows
import annotation
import apply_solution
import preamble_grants as G
import puzzle_io
import puzzle_schema
import recheck_withheld
import source_rows
import validate_annotations as V
from _check import indented as check, fails

for text in ("See preamble", "See preamble.", "see the preamble", "[See special instructions]", "(see preamble)", "*See preamble",
             "See introduction", "see rubric", "See preamble (two words)", "See preamble (4 words)", "See preamble (12, three words)",
             "See preamble (11, hyphenated)", "See preamble (4,5)", "Unclued — see preamble",
             "Unclued", "[Unclued]", "Unclued (5)",
             "See heading", "See heading.", "See the heading"):
    check(f"only points: {text}", G.only_points(text))
for text in ('[see preamble] "In Trump I reside"', "(& 37.) [see preamble] That is covered by Private Eye lark?",
             "(See preamble, but there's nothing there!)", "Brainy investigators see instructions sent out",
             "Drunkard to see about introduction to sobriety", "Competition clue phrase (see preamble) (12, four words)",
             "See preamble (anag.)", "See 10", "See above", "Preamble", "Unclued lights", "Unclued bird",
             "See heading off", "A heading", "", None):
    check(f"is a clue: {text}", not G.only_points(text))

PREAMBLE = "The actions of 48 in 49 the 16 by 52 9 provided the idea."
FIT = "A prince's lover in a Shakespeare comedy, one of the numbered words the preamble's sentence is made of."
# As a run's row stores it, its `features` block too (from_row, below).
BARE = {"definedByPreamble": True, "explanation": {"definitionFit": FIT}, "features": {"aptDefinition": False}}


def puzzle(text="See preamble", ann=BARE, **kw):
    entry = {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 7,
             "clue": {"text": text, "enumeration": "7"}, "solution": "CLAUDIO"}
    if ann:
        entry["annotation"] = copy.deepcopy(ann)
    return puzzle_schema.order({"id": "listener-1", "preamble": PREAMBLE, "preambleGrants": [], "entries": [entry], **kw})


def said(p):
    errors, warnings = V.validate_puzzle(p)[1:3]
    return [m for m in errors if m.startswith("1A")], [m for m in warnings if m.startswith("1A")]


def without(p, key):
    return {k: v for k, v in p.items() if k != key}


errors, warnings = said(puzzle())
check(f"a pointer needs no grant, type or blocks {errors}", not errors)
check(f"and draws no warning {warnings}", not warnings)
check("nor does one with its count", not said(puzzle("See preamble (two words)"))[0])
check("a preamble not read yet is no bar", not said(without(puzzle(), "preambleGrants"))[0])
check("what the preamble says is owed", any("definitionFit" in m for m in said(puzzle(ann={"definedByPreamble": True}))[0]))
filler = {**BARE, "explanation": {"definitionFit": "Nothing in the clue defines it: the preamble does."}}
check("and is not filler", any("only says that no word" in m for m in said(puzzle(ann=filler))[0]))
bare = said(without(without(puzzle(), "preamble"), "preambleGrants"))[0]
check("a pointer still needs a preamble on file", any("has no preamble" in m for m in bare) and any("'type'" in m for m in bare))
check("the flag is still needed", any("'type'" in m for m in said(puzzle(ann={"explanation": {"definitionFit": FIT}}))[0]))

for text in ("Limping emperor, one replaced by nothing", 'See preamble: "Limping emperor"'):
    errors = said(puzzle(text))[0]
    check(f"no grant, so refused: {text}", any("definedByPreamble is not allowed" in m for m in errors))
    check(f"and type and blocks are owed: {text}", all(any(f"'{k}'" in m for m in errors) for k in ("type", "blocks")))
granted = said(puzzle("Limping emperor", preambleGrants=[{"grants": ["noDefinition"], "words": "provided the idea"}]))[0]
check("a grant lifts the definition alone", any("'blocks'" in m for m in granted) and not any("not allowed" in m for m in granted))

# A counted grant is for the clues that need it.
counted = puzzle(preambleGrants=[{"grants": ["noDefinition"], "count": 1, "words": "provided the idea"}])
check("a pointer uses up no grant", G.used(counted, counted["entries"][0]) == set())

# The run's row for it, as the prompt says to write it.
row = annotate_rows.from_row([None, None, {}, None, None, FIT, None, "none", False, {"definedByPreamble": True}])
p = puzzle(ann=None)
stored = annotation.from_model(annotation.nest(row), p["entries"][0], p)
check("a row with no wp and no def is stored", stored.get("definedByPreamble") is True and "wordplay" not in stored)
p["entries"][0]["annotation"] = stored
check(f"and passes {said(p)}", said(p) == ([], []))
view = annotation.view(stored, p["entries"][0], p)
check("its words are no link words", view["type"] == [] and view["blocks"] == [] and "linkWords" not in view
      and view["markAt"]["linkWords"] == [])

# A fill states no definition for it, and still owes one for any other clue.
check("a fill owes it no definition", apply_solution.check_definitions(puzzle(ann=None), {}) == [])
check("a fill owes another one", bool(apply_solution.check_definitions(puzzle("Limping emperor", ann=None), {})))

# Withheld for having no clue: refused, and the run's to write.
NO_CLUE = "it prints no definition and no wordplay, and preambleGrants gives it no noDefinition"


def withheld(why, text="See preamble"):
    p = puzzle(text, None)
    p["entries"][0][puzzle_io.WITHHELD] = puzzle_io.withheld_note(why, p["entries"][0])
    p["entries"].append({**puzzle()["entries"][0], "number": 2, "direction": "down"})
    return p


p = withheld(NO_CLUE)
errs, warns = [], []
V.check_withheld_pointers(p, puzzle_io.withheld_clues(p), errs, warns)
check("refused in the run, by the light's own tag", len(errs) == 1 and errs[0].startswith("1A: withheld") and not warns)
errs, warns = [], []
V.check_withheld_pointers(p, puzzle_io.withheld_clues(p), errs, warns, corpus=True)
check("a warning over the corpus", len(warns) == 1 and not errs)
check("due, with what to write", AC.to_write(p, None) == ["1-across"]
      and "definitionFit" in AC.recheck_view(p, None)["1-across"])
for q, why in ((withheld("the answer is not certain: two of its letters are unchecked"), "another reason"),
               (withheld(NO_CLUE, "Limping emperor"), "a clue with words")):
    check(f"{why} stands", V.withheld_pointers(q, puzzle_io.withheld_clues(q)) == [] and not AC.refused_due(q))
q = withheld(NO_CLUE)
del q["entries"][0]["solution"], q["entries"][0][puzzle_io.WITHHELD]["answer"]
check("a light with no answer stands", V.withheld_pointers(q, puzzle_io.withheld_clues(q)) == [])
off = {"id": "listener-1", "preamble": PREAMBLE, "looseClues": True, "entries": [], "offGrid": [
    {"label": "9", "clue": {"text": "See preamble"}, "solution": "CLAUDIO"}]}
check("a clue entered off the grid is one too", V.withheld_pointers(off, {"1-offgrid": NO_CLUE}) == ["1-offgrid"])

# A line the page prints as "Unclued" is hinted as such a light in the grid is (Listener 3500), though the preamble's
# counted grant names no clue; a bare one is still owed.
line = {"label": "U", "clue": {"text": "Unclued", "enumeration": "7"}, "solution": "CLAUDIO", "annotation": copy.deepcopy(BARE)}
off = {**off, "preambleGrants": [{"grants": ["noDefinition"], "count": 1, "words": "provided the idea"}], "offGrid": [line]}
errors = [m for m in V.validate_puzzle(off)[1] if m.startswith("1-offgrid")]
check(f"an unclued line off the grid takes its hint {errors}", not errors)
check("and is asked for it", [c for c, e in puzzle_io.clues_by_id(off) if G.pointed_at(off, e)] == ["1-offgrid"])
hinted = {"label": "1", "clue": {"text": "Limping emperor", "enumeration": "7"}, "solution": "CLAUDIO",
          "annotation": copy.deepcopy(BARE)}
half = {**off, "offGrid": [hinted, {k: v for k, v in line.items() if k != "annotation"}]}
check("a run on a puzzle hinted only off the grid writes what is left", AC.to_write(half, None) == ["2-offgrid"])

p["entries"][0][puzzle_io.WITHHELD][puzzle_io.RECHECK] = puzzle_io.RECHECK_POINTER
again = AC.recheck_view(p, None)["1-across"]
check("marked, it is due with what to write and no scan to open", not puzzle_io.withheld_stands(p["entries"][0])
      and "definitionFit" in again and "scan" not in again)
check("--pointers with no puzzle marks nothing", recheck_withheld.pointers([]) == (puzzle_io.RECHECK_POINTER, []))

# The same words on two lights are the print's own; a clue's are not.
two = [{"number": n, "direction": "across", "length": 7, "clue": {"text": "See preamble (two words)"}} for n in (1, 2)]
check("two lights print one pointer", source_rows.duplicated_clues(two) == [])
for e in two:
    e["clue"]["text"] = "Limping emperor"
check("two lights with one clue lost one", source_rows.duplicated_clues(two) != [])

raise SystemExit(1 if fails else 0)
