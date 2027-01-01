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
sys.exit(1 if fails else 0)
