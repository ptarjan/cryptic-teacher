#!/usr/bin/env python3
# How a page prints its clues, and what it prints beside its grid: the line ends of verse (`clue.breaks`), which move with
# the words, and the code squares and jigsaw pieces of `figures`.
import sys

import _path  # puts tools/ on sys.path
from _check import plain as check, fails

import definitions
import enumeration
import puzzle_integrity as pi
import puzzle_schema
import solve_packet


def verse(breaks, text="The cat sat"):
    return {"number": 1, "direction": "across", "clue": {"text": text, "breaks": breaks}}


check("a line ends at a space or at the clue's end, and one place twice is an empty line",
      pi.break_faults({"entries": [verse([3, 7, 11, 11])]}) == [])
check("inside a word, out of order, past the end or three at one place is refused",
      all(pi.break_faults({"entries": [verse(bad)]}) for bad in ([4], [7, 3], [12], [3, 3, 3])))
check("a loose line is held to the same", pi.break_faults({"offGrid": [{"clue": {"text": "The cat", "breaks": [2]}}]}) != [])

moved = enumeration.moved_breaks
check("a break keeps its place among the words", moved([3, 7, 11], "The cat sat", "The dogs sat") == [3, 8, 12])
check("one whose words on both sides were changed goes", moved([7], "The cat sat on", "A dog sits by") == [])
entry = verse([3, 11])
definitions.set_clue_text(entry, "The cat sits")
check("set_clue_text moves them", entry["clue"]["breaks"] == [3, 12])
entry = verse([8, 12], "The  cat sat")
enumeration.collapse_entry_spaces(entry)
check("and so does a rewrite of the spaces", entry["clue"] == {"text": "The cat sat", "breaks": [7, 11]})

CODE = {"kind": "code", "name": "CODE", "edges": {"top": ["1", "2"], "left": ["A", "B"]}, "rows": [["P", "I/J"], ["", ""]]}
PIECE = {"kind": "piece", "name": "4", "rows": [["", "-"], ["", "7"]]}
STAVE = {"kind": "stave", "clef": "treble", "notes": ["A3", "G#4", "Eb4", "Gn4"]}


def figure_faults(*figures):
    puzzle = {"id": "listener-0", "figures": list(figures)}
    return pi.figure_faults(puzzle) + [why for why in puzzle_schema.validate(puzzle_schema.order(puzzle)) if "figures" in why]


check("a code square, a piece and a stave pass", figure_faults(CODE, PIECE, STAVE) == [])
for name, bad in (("a code with a square missing", {**CODE, "rows": [["P", "-"], ["", ""]]}),
                  ("a side with a name too many", {**CODE, "edges": {"top": ["1", "2", "3"]}}),
                  ("rows of two lengths", {**CODE, "rows": [["P"], ["", ""]]}),
                  ("a piece in two parts", {**PIECE, "rows": [["", "-"], ["-", ""]]}),
                  ("a piece with an empty column at its side", {**PIECE, "rows": [["-", ""], ["-", ""]]}),
                  ("a piece with names along its sides", {**PIECE, "edges": {"top": ["1", "2"]}}),
                  ("a stave with no notes", {"kind": "stave", "clef": "treble"}),
                  ("a stave with rows", {**STAVE, "rows": [[""]]}),
                  ("a note of no octave", {**STAVE, "notes": ["A"]}),
                  ("a code with notes", {**CODE, "notes": ["A3"]}),
                  ("a figure of no kind", {**PIECE, "kind": "drawing"})):
    check(f"{name} is refused", figure_faults(bad) != [])
BOX = {"kind": "box", "rows": [["", "Q", ""]], "at": 1.5}
check("a box under the grid passes", figure_faults(BOX) == [] == figure_faults({"kind": "box", "rows": [[""]]}))
for name, bad in (("a box cut in squares", {**BOX, "rows": [["", "", "Q"]]}), ("a box of two rows", {**BOX, "rows": [["", "Q"], ["", "Z"]]}),
                  ("a box with no room", {"kind": "box", "rows": [["Q"]]}), ("a place for no print", {"kind": "box", "rows": [[""]], "at": 1.5}),
                  ("a code with a box's place", {**CODE, "at": 1.5})):
    check(f"{name} is refused", figure_faults(bad) != [])
for name, bad in (("a label with no room", ["Title:", "", "Setter:"]), ("a label after another", ["Title:", "Setter:", "", ""])):
    check(f"{name} is refused", figure_faults({"kind": "box", "rows": [bad]}) != [])
check("a place for labels is refused", figure_faults({"kind": "box", "rows": [["Title:", "", "Setter:", ""]], "at": 1}) != [])
check("a word at the far end that is no count is refused", figure_faults({"kind": "box", "rows": [["WRITER:", "", "NAME"]]}) != [])
for row in (["", "ROCK:"], ["", "", "by", "", ""], ["Title:", "", "Setter:", ""], ["WRITER:", "", "(2,7)"], ["Theme word:", ""]):
    check(f"a box that prints {row} passes", figure_faults({"kind": "box", "rows": [row]}) == [])
check("a word in a code's square is refused", figure_faults({**CODE, "rows": [["ROCK:", *row[1:]] for row in CODE["rows"]]}) != [])
check("two boxes are refused", "two boxes" in str(figure_faults(BOX, BOX)))
for what in ({"dimensions": {"cols": 1, "rows": 3}}, {"edgeLabels": {"bottom": {"caption": "S"}}}):
    check(f"a box beside {list(what)[0]} that leave it no place is refused", pi.figure_faults({"figures": [BOX], **what}) != [])
# --- a small grid or drawing, beside the grid or inside the preamble ---
DIAGRAM = {"kind": "diagram", "name": "EXAMPLE", "rows": [["C", "A", "#"], ["", "", "-"]], "numbers": [["1", "", ""], ["", "", ""]],
           "bars": [".r.", "b.."], "circled": [[1, 0]], "shaded": [[0, 1]]}
SKETCH = {"kind": "sketch", "size": [4, 3], "lines": [{"points": [[0, 0], [4, 3]], "dashed": True, "arrow": True}],
          "circles": [[2, 1.5, 1]], "words": [{"at": [2, 1.5], "text": "FOLD"}]}
CLOSED = {"points": [[0, 0], [4, 0], [4, 3], [0, 0]], "shaded": True}
check("a diagram, one to fill and a sketch pass", figure_faults(DIAGRAM, {**DIAGRAM, "fill": True}, SKETCH) == [])
check("and a sketch with a shape shaded", figure_faults({**SKETCH, "lines": [CLOSED]}) == [])
for name, bad in (("a circle in a black square", {**DIAGRAM, "circled": [[2, 0]]}), ("a square shaded twice", {**DIAGRAM, "shaded": [[0, 0], [0, 0]]}),
                  ("bars of another shape", {**DIAGRAM, "bars": [".r."]}), ("bars that are none", {**DIAGRAM, "bars": ["...", "..."]}),
                  ("numbers of another shape", {**DIAGRAM, "numbers": [["1"]]}), ("a number in a black square", {**DIAGRAM, "numbers": [["", "", "1"], [""] * 3]}),
                  ("nothing to fill", {"kind": "diagram", "fill": True, "rows": [["A"]]}), ("a code with circles", {**CODE, "circled": [[0, 0]]}),
                  ("a sketch with rows", {**SKETCH, "rows": [["A"]]}), ("a sketch of no size", {k: v for k, v in SKETCH.items() if k != "size"}),
                  ("a circle out of the sketch", {**SKETCH, "circles": [[0, 0, 1]]}), ("a word out of it", {**SKETCH, "words": [{"at": [5, 0], "text": "A"}]})):
    check(f"{name} is refused", figure_faults(bad) != [])


def inside(figure, preamble="Fold as here: then solve.", **more):
    return pi.figure_faults({"preamble": preamble, "figures": [{**figure, "after": "as here:"}], **more})


check("a figure stands inside the preamble after words found there once", inside(DIAGRAM) == [] == inside(SKETCH)
      and "0 times" in str(inside(DIAGRAM, "Solve.")) and "2 times" in str(inside(DIAGRAM, "as here: as here:")))
check("but not one the solver writes in, nor where a report stands for the preamble", all(
    inside(f) for f in ({**DIAGRAM, "fill": True}, CODE)) and inside(DIAGRAM, preambleReport={"from": "answers", "text": "A"}) != [])
told = "\n".join(solve_packet.preamble_lines({"preamble": "Fold as here: go.", "figures": [
    {**DIAGRAM, "after": "as here:"}, {**DIAGRAM, "fill": True}, SKETCH, STAVE]}))
for want in ("In the preamble, after 'as here:', it prints this diagram", "1:C | (A) | #", "bars right of the squares (column, row, from 0) 1,0",
             "its empty squares are for the solver to fill", "a dashed arrow 0,0 to 4,3", "'FOLD' at 2,1.5", "A3 G#4 Eb4 Gn4"):
    check(f"the packet tells {want!r}", want in told)
check("an example is not said to be the solver's", told.count("for the solver to fill") == 1)
check("the packet says bars are left out", "for the solver to add" in "\n".join(solve_packet.bar_lines({"barsToAdd": True}))
      and solve_packet.bar_lines({}) == [])
check("and that squares are to be blacked out", "black out squares" in "\n".join(solve_packet.bar_lines({"blocksToAdd": True})))
LINKED = {"entries": [{"number": 3, "direction": "across", "group": ["3-across", "7-down"]}, {"number": 7, "direction": "down"},
                      {"number": 12, "direction": "across", "group": ["12-across", "7-down"]}]}
check("the packet says where two linked answers share a light", solve_packet.shared_link(LINKED, LINKED["entries"][0])
      == "    its answer runs through 3-across + 7-down; 7-down also ends the answer clued at 12-across"
      and solve_packet.shared_link(LINKED, LINKED["entries"][1]) is None
      and solve_packet.shared_link({"entries": LINKED["entries"][:2]}, LINKED["entries"][0]) is None)
marks = "\n".join(solve_packet.marked_lines({"marked": [
    {"x": 0, "y": 0, "stroke": "/", "split": True}, {"x": 2, "y": 1, "text": "*", "shaded": True}, {"x": 1, "y": 1}, {"x": 3, "y": 0, "stroke": "\\"},
    {"x": 4, "y": 0, "shaded": "unsure"}]}))
check("the packet tells the squares the page marks, and those it splits apart", all(want in marks for want in (
    "2,1 '*' shaded; 1,1 outlined; 3,0 stroke \\; 4,0 shaded? (our", "SPLIT SQUARES", "middle: 0,0 (/).")) and solve_packet.marked_lines({}) == [])
check("two pieces of one name are refused", "named 4" in str(figure_faults(PIECE, PIECE)))

sys.exit(1 if fails else 0)
