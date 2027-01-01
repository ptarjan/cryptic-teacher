#!/usr/bin/env python3
"""run_lights: clues that name their lights by the end squares of straight runs (Listener 1103), and what holds such a page."""
import sys

import _path  # puts tools/ on sys.path
import puzzle_integrity
import run_lights
from _check import detailed_got as check, fails

EDGES = {"top": {"labels": ["1", "2", "3", "4"]}, "left": {"labels": ["A", "B", "C"]}}
ROWS = ["...."] * 3
PREAMBLE = "Lines A and C, reading from left to right, are a 4-word Shakespearean quotation. All clues are quotations."


def line(label, count="3", text="The dull \u2014\u2014s"):
    return {"label": label, "clue": {"text": text, "enumeration": count}}


LINES = [line("(A1\u2013C1)"), line("(A1\u2013C3)"), line("(A2\u2013B3)+(C4\u2013B4)", "4"),
         {"noAnswer": True, "clue": {"text": "A2=B1"}}]


def held(lines=LINES, edges=EDGES, rows=ROWS, preamble=PREAMBLE):
    return run_lights.puzzle_body(lines, edges, rows, preamble)[1] or ""


body, why = run_lights.puzzle_body(LINES, EDGES, ROWS, PREAMBLE)
check("a page named by runs is laid", body and not why, why)
lights = {e["label"]: [(c["x"], c["y"]) for c in e["cells"]] for e in body["entries"]}
check("a run goes down, aslant, or on into a second run", [lights.get(k) for k in ("A1-C1", "A1-C3", "A2-B3+C4-B4")] == [
    [(0, 0), (0, 1), (0, 2)], [(0, 0), (1, 1), (2, 2)], [(1, 0), (2, 1), (3, 2), (3, 1)]], lights)
moved = {**body, "entries": [{**body["entries"][0], "label": "A1-C3"}, *body["entries"][1:]]}
check("a laid page is known by its labels, and not with one label wrong", run_lights.laid(body) and not run_lights.laid(moved))
quoted = [e for e in body["entries"] if e["clue"].get("missing")]
check("the preamble's lines are unclued lights", [(e["label"], e["direction"], e["length"]) for e in quoted] == [
    ("A", "across", 4), ("C", "across", 4)], quoted)
check("a line with no answer stays beside the grid", body["offGrid"] == [{"clue": {"text": "A2=B1"}, "noAnswer": True}], body["offGrid"])
check("the form is known by every label", run_lights.named_by_runs(LINES) and not run_lights.named_by_runs([*LINES, line("7")])
      and not run_lights.named_by_runs(LINES[3:]))


def paths(puzzle):
    flags = []
    puzzle_integrity.check_paths({"id": "listener-1", "dimensions": {"cols": 4, "rows": 3}, "edgeLabels": EDGES, **puzzle}, flags)
    return [why for _, _, why in flags if "along the grid's edges" in why]


other = {**body, "entries": [{**e, "label": "B"} if e["label"] == "A" else e for e in body["entries"]]}
check("a quoted row is its letter's squares, and not another row's", not paths(body) and "its label 'B'" in " ".join(paths(other)), (paths(body), paths(other)))
noted = run_lights.puzzle_body([line("(A1\u2013C1)", "", "It is twice \u2014\u2014. (3) [Shortest spelling.]")], EDGES, ROWS, "")[0]
check("a count before the setter's note is the count", noted and noted["entries"][0]["clue"] == {
    "text": "It is twice \u2014\u2014.", "enumeration": "3", "countNote": "[Shortest spelling.]"}, noted)
for what, got, said in (
        ("edges nobody has seen", held(edges=None), "no edgeLabels"),
        ("a bar in the grid", held(rows=["..r.", "....", "...."]), "bars or blocks"),
        ("a run that is not straight", held([line("(A1\u2013C2)")]), "no straight runs"),
        ("a square off the grid", held([line("(A1\u2013D1)", "4")]), "no straight runs"),
        ("a count that is not the run's", held([line("(A1\u2013C1)", "4")]), "not the count"),
        ("one light twice", held([line("(A1\u2013C1)")] * 2), "another clue's"),
        ("a quoted line the grid has not", held(preamble=PREAMBLE.replace("A and C", "A and G")), "line G is no row")):
    check(f"held: {what}", said in got, got)

# Listener 2533: columns named by letters, whose clues stand under the rows they go down, and words that footprints walk.
NAMED = {"top": {"labels": ["a", "b", "c"]}, "left": {"labels": ["1", "2", "3", "4", "5", "6"]}}
SQUARES = ["..."] * 6
WALK = "Two characters proceed in an appropriate manner from a2 to a3. The letters of the 6 down clues are to be mixed."


def column(label, heading=None):
    return {**({"heading": heading} if heading else {}), "label": label, "clue": {"text": "Part of plant"}}


def foot(x, y, turn=0, **more):
    return {"shapes": [{"path": "M -0.2 0 L 0.2 0"}], "at": [x, y], "turn": turn, **more}


LISTS = [{**line("a1\u2013c1"), "heading": "Clues\u2014normal: Across"}, {**line("b2-b5", "4"), "heading": "Down"},
         column("a", "Clues\u2014mixed: 1-3"), column("b"), column("c"), column("a", "4-6"), column("b"), column("c")]
FEET = [foot(0.5, 1.3, repeat={"times": 2, "step": [1, 0]}), foot(2.6, 1.6, 45), foot(2.5, 2.3, 180, repeat={"times": 2, "step": [-1, 0]}),
        foot(0.2, 2.6, 99), {"points": [[2.5, 1.9], [2.5, 2.1]], "arrow": True}]


def walked(lines=LISTS, drawn=FEET, preamble=WALK):
    got, why = run_lights.puzzle_body(lines, NAMED, SQUARES, preamble, drawn)
    return got or {}, why or ""


got, why = walked()
check("the form is known by lists under rows, beside a light named by its squares",
      run_lights.named_by_runs(LISTS) and not run_lights.named_by_runs(LISTS[2:]) and not why, why)
check("a column under rows is named by its end squares", [e["label"] for e in got.get("entries", ())] == [
    "a1-c1", "b2-b5", "a1-a3", "b1-b3", "c1-c3", "a4-a6", "b4-b6", "c4-c6"], got)
check("the lists keep their headings", [(g["heading"], len(g["lights"])) for g in got.get("clueGroups", ())] == [
    ("Clues\u2014normal: Across", 1), ("Down", 1), ("Clues\u2014mixed: 1-3", 3), ("4-6", 3)], got.get("clueGroups"))
check("lights of one column that overlap are shared, and the first form has none", got.get("sharedLights") is True and "sharedLights" not in body)
check("the footprints walk row by row, each row the way its toes point", [[(c["x"], c["y"]) for c in u["cells"]] for u in got.get("unclued", ())] == [
    [(0, 1), (1, 1), (2, 1), (2, 2), (1, 2), (0, 2)]], got.get("unclued"))
check("no walk where the preamble says none", "unclued" not in walked(preamble="")[0])
check("a label of two numbers names no light", run_lights.run_label({"label": "3-5"}) is None and run_lights.run_label({"label": "a1-b2"}) is None)
for what, why, said in (
        ("a list with a column left out", walked([*LISTS[:3], *LISTS[4:]])[1], "not one for each column"),
        ("a light named by squares with no count", walked([line("a1-c1", ""), *LISTS[1:]])[1], "not the count"),
        ("a walk and no footprints", walked(drawn=None)[1], "no footprints"),
        ("two footprints in one square", walked(drawn=[*FEET, foot(0.4, 1.7)])[1], "two footprints"),
        ("toes both ways in a row", walked(drawn=[foot(0.5, 1.3, 180), *FEET[1:], foot(1.5, 1.3)])[1], "do not point one way"),
        ("a walk that ends elsewhere", walked(preamble=WALK.replace("a3", "c3"))[1], "do not go row by row")):
    check(f"held: {what}", said in why, why)
sys.exit(1 if fails else 0)
