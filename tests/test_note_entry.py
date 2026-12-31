#!/usr/bin/env python3
"""Answers entered as the notes they name (tools/note_entry.py, the Listener book's "Symphony in C")."""
import sys

import _path  # puts tools/ on sys.path
import genius_puzzles
import note_entry
import puzzle_integrity
from _check import got_want_below as same, fails

SAYS = ("Solvers are invited to harmonise the inconsistent notation and to enter the notes in the grid. "
        "The composer sprinkled his work with accents but the one accidental should be noted.")
STEP = [{"op": "noteName"}]


def entry(number, y, answer, entered, steps):
    return {"number": number, "direction": "across", "position": {"x": 0, "y": y}, "length": len(entered), "clue": {"text": "Drink"}, "solution": entered,
            **({"alteration": {"from": answer, "steps": steps}} if steps else {})}


def page(tea="BABAG", flat=(1, 1), second=("DEFLATED", "DEED"), says=SAYS, words="enter the notes in the grid"):
    return {"id": "x-1", "preamble": says, "noteNames": {"words": words, **({"flat": dict(zip("xy", flat))} if flat else {})},
            "entries": [entry(1, 0, "TEABAG", tea, STEP), entry(2, 1, *second, STEP), entry(3, 2, None, "DEB", None)]}


def altered(puzzle):
    flags = []
    puzzle_integrity.check_alterations(puzzle, flags)
    return [why for _, _, why in flags]


for answer, entered in (("CREMEDELACREME", "CDEDEACDE"), ("SOLDOH", "GC"), ("RELACHE", "DACBE"), ("FADED", "FDED"), ("REBECCA", "DBECCA")):
    same(f"{answer} is notes", note_entry.names(answer, entered), True)
same("each way to read a name", sorted(note_entry.notes("FADED")), [("FADED", ()), ("FDED", ())])
same("FLAT flattens the note before it", note_entry.notes("DEFLATED") >= {("DEED", (1,))}, True)
same("a word that names no notes", note_entry.notes("SMITE"), set())
same("the page as solved", altered(page()), [])
same("a wrong note is refused", altered(page(tea="BABAD"))[-1], "1-across: step 1 'noteName' does not turn TEABAG into BABAD")
same("the accidental filed elsewhere is refused", altered(page(flat=(0, 1))),
     ["noteNames: the answers make the notes at [(1, 1)] flat, not the one accidental filed"])
same("and one no answer makes", altered(page(second=("REMEDE", "DEDE"))),
     ["noteNames: the answers make the notes at [] flat, not the one accidental filed"])
same("a preamble with the word in bold (Listener 3280)", altered(page(says=SAYS.replace("the notes", "the **notes**"), words="enter the **notes** in the grid")), [])
same("a preamble that says nothing of notes", altered(page(says="Enter the notes in the grid; the one accidental is noted."))[0],
     "noteNames: the preamble does not have the notes that the answers name entered")
same("a fill's step is found", genius_puzzles.steps_for("TEABAG", "BABAG", puzzle_integrity.fill_ops(page(), "1-across"),
                                                         ops=puzzle_integrity.alteration_ops(page())), STEP)
plain = {k: v for k, v in page().items() if k != "noteNames"}
same("a page that files no notes has no such step", "noteName" in puzzle_integrity.fill_ops(plain, "1-across"), False)

sys.exit(1 if fails else 0)
