#!/usr/bin/env python3
# Listener 3841's three forms, each switched on by the puzzle: unclued entries read two ways through squares of two
# letters (openGrid.uncluedChoices), lines that run aslant (openGrid.aslant), and lines entered as another word.
#
#     python3 tests/test_open_grid_choices.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import _path  # puts tools/ on sys.path
import hand_answers as H
import open_grid
import puzzle_integrity
import puzzle_paths
from _check import indented as check, fails

filed = json.loads(puzzle_paths.find("listener-3841").read_text(encoding="utf-8"))


def changed(without=None, **openGrid):
    p = copy.deepcopy(filed)
    p["openGrid"].update(openGrid)
    if without:
        del p["openGrid"][without]
    return p


def said(puzzle, words):
    return any(words in why for why in open_grid.faults(puzzle))


def shape(puzzle):
    flags = []
    puzzle_integrity.check_puzzle_text(puzzle, flags)
    return [why for _, _, why in flags]


check("the filed page stands", open_grid.faults(filed) == [] and shape(filed) == [])
check("two readings of a path need uncluedChoices", said(changed(without="uncluedChoices"), "`uncluedPaths` are of"))
check("a diagonal path needs aslant", said(changed(without="aslant"), "has a `path`"))
check("aslant counts its lines", said(changed(aslant=2), "`aslant` counts"))
p = changed()
p["offGrid"][18]["path"] = "5,3 5,4 5,5"
check("an aslant line runs along a diagonal", said(p, "one diagonal"))
p = changed()
p["uncluedPaths"][1]["solution"] = p["uncluedPaths"][0]["solution"]
check("the two readings share out each square's letters", said(p, "do not share out"))
p = changed()
p["preamble"] = p["preamble"].replace("with one choice of letter", "with a letter")
check("the preamble says what each choice gives", said(p, "`uncluedPaths` are of"))

p = changed()
p["preambleGrants"] = [g for g in p["preambleGrants"] if g["grants"] != ["replacedWord"]]
check("a coded line's length needs the replacedWord grant", any("16-offgrid" in why for why in shape(p)))
del p["offGrid"][15]["alteration"], p["offGrid"][15]["solution"]
check("and so does filing it",
      "goes in as another word" in (H.fill_off_grid(p, 16, "ADMINISTRATION>RUNNINGSORE") or ""))
p = changed()
check("a count with its breaks unsaid holds the answer to its total",
      "counts 12" in (H.fill_off_grid(p, 15, "SALMONCOBLE", replace=True) or ""))
check("and takes one of that length", H.fill_off_grid(p, 15, "SALMONCOBLES", replace=True) is None)

raise SystemExit(bool(fails))
