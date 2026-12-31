#!/usr/bin/env python3
"""The finished picture (`finish`, docs/PUZZLE_FORMAT.md): what puzzle_integrity refuses, how two readers type and file it
(tools/finished.py), where it is held back as the answer it is, and that a letter can be read on every paint of it.
tests/test_finish.js looks at it in a browser. The puzzles here are made up."""
import _path  # puts tools/ on sys.path
import json
import pathlib
import re
import sys
import tempfile
from unittest import mock

import annotate_check
import annotation
import file_typed_pages
import finished
import puzzle_integrity as pi
import puzzle_schema
import shims
import solve_packet
from _check import detailed_got as check, fails

ROOT = pathlib.Path(__file__).resolve().parent.parent
WHITE = {(x, y): "ABCDEFGHI"[3 * y + x] for x in range(3) for y in range(3) if (x, y) != (2, 2)}
GRID = {"id": "listener-1", "dimensions": {"rows": 3, "cols": 3}, "bars": ["r..", "...", "..."],
        "marked": [{"x": 0, "y": 0, "shaded": True}, {"x": 1, "y": 0, "circle": True}, {"x": 1, "y": 1}],
        "drawn": [{"points": [[0, 0], [1, 1]]}]}


def faults(more=None, **finish):
    puzzle = {**GRID, **(more or {}), "finish": {**finish, "caption": "A boat"}}
    return pi.finish_faults(puzzle, WHITE) + [w for w in puzzle_schema.validate(puzzle_schema.order(puzzle)) if "finish" in w]


ROUND, HEX = {"board": {"shape": "round"}}, {"board": {"shape": "hex"}}
for name, got in {
        "shading and colours": faults(cells=[".s.", "rgb", "xy."]), "bars": faults(bars=[".r.", "b..", "..."]),
        "lines": faults(lines=[{"points": [[0, 0], [2, 2.5]], "dashed": True, "arrow": True}, {"points": [[1, 1]]}]),
        "signs": faults(signs=[{"x": 0, "y": 1, "text": "*"}, {"x": 2, "y": 0, "stroke": "/"}, {"x": 0, "y": 2}, {"x": 0, "y": 0, "circle": True}]),
        "changed letters": faults(letters=[{"x": 0, "y": 0, "letter": "Z"}]),
        "colours, signs and lines on a round board": faults(ROUND, cells=["r..", "...", "..."], signs=[{"x": 0, "y": 1}], lines=[{"points": [[0, 0], [1, 1]], "dashed": True}]),
        "a curve": faults(lines=[{"circle": [1.5, 1.5, 1]}]), "colours on a hexagon board": faults(HEX, cells=["r..", "...", "..."])}.items():
    check(f"{name} pass", got == [], got)
for said, got in {
        "no picture": faults(), "not 3 rows": faults(cells=["s..", "..."]), "`bars` is not 3 rows": faults(bars=["r...", "...", "..."]),
        "`cells` has nothing": faults(cells=["..."] * 3), "`bars` has nothing": faults(bars=["..."] * 3),
        "colour at (2, 2) is on no square": faults(cells=["...", "...", "..r"]), "(0, 0) is printed shaded": faults(cells=["s..", "...", "..."]),
        "bars` on a `board`": faults(ROUND, bars=[".r.", "...", "..."]), "right of (2, 0) is not between": faults(bars=["..r", "...", "..."]),
        "below (2, 1) is not between": faults(bars=["...", "..b", "..."]), "right of (0, 0) is printed": faults(bars=["+..", "...", "..."]),
        "off the grid by more": faults(lines=[{"points": [[0, 0], [19, 0]]}]), "finished dot": faults(lines=[{"points": [[1, 1]], "arrow": True}]),
        "shape 1 is printed already": faults(lines=GRID["drawn"]), "has a `layer`": faults(lines=[{"circle": [1, 1, 0.5], "layer": "behind"}]),
        "two finished signs": faults(signs=[{"x": 0, "y": 1}, {"x": 0, "y": 1, "circle": True}]),
        "sign at (2, 2) is on no": faults(signs=[{"x": 2, "y": 2}]), "sign at (1, 0) is printed": faults(signs=[{"x": 1, "y": 0, "circle": True}]),
        "sign at (1, 1) is printed": faults(signs=[{"x": 1, "y": 1}]),
        "two finished letters": faults(letters=[{"x": 0, "y": 0, "letter": "Y"}, {"x": 0, "y": 0, "letter": "Z"}]),
        "letter at (2, 2) is on no": faults(letters=[{"x": 2, "y": 2, "letter": "Z"}]),
        "does not change": faults(letters=[{"x": 0, "y": 0, "letter": "A"}]),
        "finish.cells": faults(cells=["q..", "...", "..."])}.items():
    check(f"a fault says {said!r}", any(said in why for why in got), got)
for what, bad in {"a picture with no caption": {"cells": ["s"]}, "a blank caption": {"cells": ["s"], "caption": " "},
                  "a shaded sign": {"signs": [{"x": 0, "y": 0, "shaded": True}], "caption": "A"}}.items():
    check(f"{what} is no `finish`", any("finish" in w for w in puzzle_schema.validate({**GRID, "finish": bad})))
flags = []
pi.check_extra_cells({**GRID, "marked": [], "drawn": [{"points": [[0, 0]]}], "finish": {"caption": "A"}, "entries": []}, flags)
check("the puzzle check asks for them", any("no picture" in why for *_, why in flags), flags)

UNDER = {"preamble": "Solvers must write a word in the space below the grid."}
check("words under the grid stand in place of a picture", faults(UNDER, under=["ELIGIBLE"]) == [], faults(UNDER, under=["ELIGIBLE"]))
for said, got in {"the preamble has none written there": faults(under=["ELIGIBLE"]), "lines of its caption": faults(UNDER, under=["A"], cells=["s..", "...", "..."]),
                  "finish.under": faults(UNDER, under=[" "])}.items():
    check(f"a fault of the words under the grid says {said!r}", any(said in why for why in got), got)
check("they are typed a line each", finished.read("caption: A\nunder: LEFT\nunder: RIGHT\n") == ({"caption": "A", "under": ["LEFT", "RIGHT"]}, None))

# --- what a reader types ---
TYPED = """caption: A boat
caption: AT SEA
cells: .s.
cells: rgb
cells: ...
bars: .r.
line: 0,0 1.5,2 dashed arrow
line: 1,1
drawn: {"points": [[0, 0], [2, 1]], "dashed": true}
sign: 2,0 "*" circle
sign: 0,1
letter: 1,2 Z
"""
WANT = {"caption": "A boat\nAT SEA", "cells": [".s.", "rgb", "..."], "bars": [".r."],
        "lines": [{"points": [[0, 0], [1.5, 2]], "dashed": True, "arrow": True}, {"points": [[1, 1]]}, {"points": [[0, 0], [2, 1]], "dashed": True}],
        "signs": [{"x": 2, "y": 0, "text": "*", "circle": True}, {"x": 0, "y": 1}], "letters": [{"x": 1, "y": 2, "letter": "Z"}]}
check("a typed picture reads", finished.read(TYPED) == (WANT, None), finished.read(TYPED))
for bad in ("cells: .s.", "caption: A\nshaded: 1,1", "caption: A\nline: 0,0 1,1 thick", "caption: A\nsign: 1,1 big", "caption: A\nletter: 1,1", "caption: A\ndrawn: {"):
    check(f"{bad!r} is refused", finished.read(bad)[0] is None)
check("two readers alike settle it, one alone or two that differ do not", finished.settled({"a": TYPED, "b": TYPED})[1] == WANT
      and finished.settled({"a": TYPED})[1] is None and finished.settled({"a": TYPED, "b": TYPED.replace("rgb", "rgg")})[1] is None
      and finished.settled({"a": TYPED, "b": TYPED.replace("line: 1,1\n", "")})[1] is None)
CURVED = TYPED.replace("line: 0,0 1.5,2 dashed arrow\nline: 1,1\n", 'drawn: {"circle": [1.3, 1.2, 0.9]}\n')
DRAWN = 'drawn: {"points": [[0, 0], [2, 1]], "dashed": true}\n'
check("a curve wants a later reader's \"same\", as one of `drawn` does", finished.settled({"b": CURVED, "a": CURVED.replace(
    'drawn: {"circle": [1.3, 1.2, 0.9]}\n' + DRAWN, "drawn: same\n")})[1]["lines"][0] == {"circle": [1.3, 1.2, 0.9]})
with mock.patch.object(file_typed_pages, "shape_values", lambda readings: ({"drawn": readings["drawn"][0]}, None)):
    near = {**WANT, "lines": [{"points": [[0, 0.1], [1.5, 2]]}]}
    check("lines are compared by the rule for `drawn`", file_typed_pages.finish_agreed([WANT, near]) == WANT)

table = "page\tattribute\tvalue\tlooked\nlistener-1\tfinish\t{}\told\nlistener-1\tblank\t[]\tkept\n"
rows = finished.with_rows(table, "listener-1", {"a": WANT, "b": WANT}, "2026-01-01")
check("a picture no page prints says it was worked out",
      "a, worked out from the solved grid" in finished.with_rows(table, "listener-1", {"a": WANT}, "2026-01-01", finished.WORKED))
with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp) / "t.tsv"
    path.write_text(rows, encoding="utf-8")
    seen = file_typed_pages.seen_shapes(path)["listener-1"]
    check("its rows take the place of the page's old ones, and are filed with the page's other shapes",
          seen == {"blank": [[]], "finish": [WANT, WANT]} and file_typed_pages.shape_values({"finish": seen["finish"]}) == ({"finish": WANT}, None), seen)
    folder = pathlib.Path(tmp) / "typed"
    for reader in ("a", "b"):
        (folder / reader).mkdir(parents=True)
        (folder / reader / "listener-1.finish").write_text(TYPED, encoding="utf-8")
    wrote, puzzle = [], {**GRID, "entries": [], "source": {"acquiredBy": "x"}}
    with mock.patch.object(file_typed_pages, "SHAPES_SEEN", path), mock.patch.object(finished.puzzle_paths, "find", lambda pid: path), \
            mock.patch.object(finished.puzzle_io, "read_puzzle_file", lambda p: puzzle), \
            mock.patch.object(file_typed_pages, "write_checked", lambda tool, series, p, file, dated, replace: (wrote.append(p), ("filed" if file else "files", p))[1]):
        was = path.read_text(encoding="utf-8")
        listed_only = finished.main(["file", str(folder)])
        check("a list writes no row", listed_only == 0 and path.read_text(encoding="utf-8") == was)
        check("filing puts it on the puzzle and keeps the readings", finished.main(["file", str(folder), "--file"]) == 0
              and wrote[-1] == {**puzzle, "finish": WANT} and path.read_text(encoding="utf-8").count("\tfinish\t") == 2)
kinds = list(finished.listed().values())
check("the list has the 204 puzzles and three unclear ones", len(kinds) == 207 and kinds.count("unclear") == 3, len(kinds))

# --- held back as an answer ---
SECRET = "Quagga in moonlight"


def entry(n, solution):
    return {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 3,
            "clue": {"text": "Small animal", "enumeration": "3"}, **({"solution": solution} if solution else {})}


def whole(*solutions):
    return {"id": "listener-1", "number": 1, "date": "1931-01-01", "dimensions": {"rows": 2, "cols": 3}, "source": {"url": "x", "acquiredBy": "x"},
            "solutions": {"origin": "published"}, "entries": [entry(n, s) for n, s in enumerate(solutions, 1)],
            "finish": {"cells": ["sss", "..."], "caption": SECRET}}


check("a puzzle with all its answers carries it to the browser", shims.browser_puzzle(whole("CAT", "DOG")).get("finish"))
check("one with an answer missing, or none, does not", all(SECRET not in shims.shim_text(pathlib.Path("listener-1.json"), whole(*s))
                                                            for s in (("CAT", None), (None, None))))
check("a solver's packet does not speak of it", SECRET not in str(solve_packet.packet(annotation.view_puzzle(whole("CAT", None)))))
check("nor does the view a hint is written from", "finish" not in annotate_check.VIEW_KEYS)

# --- the paints ---
css, shared = [(ROOT / "web" / name).read_text(encoding="utf-8") for name in ("app.css", "shared.css")]
app = (ROOT / "web" / "app" / "finish.js").read_text(encoding="utf-8")
paints = dict(re.findall(r"\.fin-(\w+) \{ --fin: (#\w{6}); \}", css))
named = dict(re.findall(r"(\w): \"(\w+)\"", re.search(r"COLOURS = \{(.*?)\}", app)[1]))
signs = puzzle_schema.SCHEMA["properties"]["finish"]["properties"]["cells"]["items"]["pattern"]
check("the format, the app and the styles have the same colours", set(re.search(r"\[(.*)\]", signs)[1]) == set(named) | {"."}
      and set(named.values()) == set(paints) | {"black"}, (signs, named, paints))


def rgb(colour):
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


def light(colour):
    return sum(k * (c / 12.92 if (c := v / 255) <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for k, v in zip((0.2126, 0.7152, 0.0722), colour))


def contrast(a, b):
    a, b = sorted((light(a), light(b)))
    return (b + 0.05) / (a + 0.05)


inks, papers = [[rgb(c) for c in re.findall(rf"--{name}: (#\w{{6}})", shared)] for name in ("cellfg", "cellbg")]
dims = [int(n) / 100 for n in re.findall(r"#grid\.finished \{ --fin-dim: (\d+)%", css)]
lines = [rgb(c) for c in re.findall(r"--fin-line: (#\w{6})", css)]
check("a light and a dark scheme are found", len(inks) == len(papers) == len(lines) == 2 and dims == [0, 0.2, 0], (inks, papers, lines, dims))
for scheme, ink, paper, dim, line in zip(("light", "dark"), inks, papers, dims, lines):
    for name, paint in paints.items():
        shown = [dim * i + (1 - dim) * p for i, p in zip(ink, rgb(paint))]
        check(f"{scheme}: a letter reads on {name}", contrast(ink, shown) >= 4.5, contrast(ink, shown))
        apart = max(abs(a - b) for a, b in zip(shown, paper))
        check(f"{scheme}: {name} is no plain square", apart >= 40, apart)
    check(f"{scheme}: a letter reads on black, and a line on the paper", contrast(paper, ink) >= 4.5 and contrast(line, paper) >= 4.5, contrast(line, paper))

sys.exit(1 if fails else 0)
