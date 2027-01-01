#!/usr/bin/env python3
"""tools/settled_grid.py: a grid settled another way than by two readers is taken only where its evidence, run again,
holds; and one file under two readers' names is not two typings, while two readers who agree are."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import code_pins
import puzzle_integrity
import reconstruct_grid
import settled_grid as sg
from _check import got_want_expected_brackets as check, fails

ROWS = ["....b.+..b..", "....b....+r.", "rrrrb....b..", "...bbrrr.b.b", "rrrrb.b..bb.", "..b.++bb.b..",
        ".bb..+rb....", "b.b....++rr.", "..brrr.b....", "..b....+rrr.", "rrb..b.b....", "....r......."]
CLUES = {k: ("a clue", str(len(cells))) for k, cells in sg.lights_named(ROWS, {}).items()}
BARE = {k: (text, None) for k, (text, _) in CLUES.items()}


def flipped(y, x):
    """ROWS with the bar right of one square read the other way."""
    rows = [list(r) for r in ROWS]
    rows[y][x] = {".": "r", "r": ".", "b": "+", "+": "b"}[rows[y][x]]
    return ["".join(r) for r in rows]


OFF = flipped(0, 6)


def why(line, lists=(CLUES, CLUES), readers=()):
    return sg.checked(line, lists, readers)[1]


def says(what, line, part, **kw):
    got = why(line, **kw) or "taken"
    check(what, part if part in got else got, part)


with tempfile.TemporaryDirectory() as tmp:
    at = Path(tmp)
    line = {"id": "listener-1", "rows": ROWS, "by": "opus", "evidence": ["seen"], "folder": at}
    counts = {**line, "method": "counts"}

    def grid(name, rows):
        (at / name).write_text("\n".join(rows) + "\n")
        return name

    def measured(name, rows):
        (at / name).write_text(json.dumps([{"rows": rows, "lattice": [[1], [1]]}]))
        return name

    got, no = sg.checked(counts, [CLUES, CLUES])
    check("a grid its clue counts fill is settled", (no, got and got["row"][:4]), (None, ["listener-1", "counts", "1.0000", "opus"]))
    check("it counts as itself and its evidence", list(sg.witnesses(got).values()), [ROWS, ROWS])
    sg.record(got, at / "table.tsv")
    check("the record is kept", (at / "table.tsv").read_text(), "listener-1\tcounts\t1.0000\topus\tthe typed clue lists\tseen\n")

    two = ("Each clue gives a sum. The first number in brackets is the number of digits in the clue answer; the second number "
           "is the length of the grid entry. No entry begins with zero.")
    both = {k: (text, f"{int(n) + 1},{n}") for k, (text, n) in CLUES.items()}
    some = sorted(both)[0]
    check("a second number the page says is the entry's holds the light", sg.checked(counts, [both, both], (), two)[1], None)
    check("without that word two numbers are one length", "does not fill" in (sg.checked(counts, [both, both])[1] or ""), True)
    for said in (f"{both[some][1]}1", CLUES[some][1], None, both[some][1].split(",")[0] + ",2,3"):
        off = {**both, some: ("a clue", said)}
        check(f"a count of {said} there holds nothing", f"not the length of the entry in ['{some}']" in
              (sg.checked(counts, [off, off], (), two)[1] or ""), True)
    for other in ("The first number in brackets is the length of the answer; the second number is its page.",
                  "The second number is the length of the grid entry."):
        check("another word of two numbers is no such page", sg.ANSWER_ENTRY.search(other), None)
    first = next(k for k, cells in sg.lights_named(ROWS, {}).items() if len(cells) == 5)
    worded = {**CLUES, first: ("a clue (5, two words)", "")}
    check("a count in words holds its light", sg.checked(counts, [worded, worded])[1], None)
    says("and a wrong one does not", counts, first, lists=[{**CLUES, first: ("a clue (6, two words)", "")}] * 2)
    # Listener 2487: "Either of two appropriate semantemes must be omitted from the answers to the Across clues"
    lengths = {k: int(n) for k, (_, n) in CLUES.items()}
    longer = {k: ("a clue", str(n + 2 * k.endswith("across"))) for k, n in lengths.items()}
    omits = "Either of two appropriate semantemes must be omitted from the answers to the Across clues."
    own = {**counts, "id": "listener-2487"}
    check("counts two over by the preamble's word hold the grid", sg.checked(own, [longer, longer], (), omits)[1], None)
    check("not without that word", "does not fill" in (sg.checked(own, [longer, longer])[1] or ""), True)
    one = next(k for k in longer if k.endswith("across"))
    check("nor with one light off it", one in (sg.checked(own, [{**longer, one: CLUES[one]}], (), omits)[1] or ""), True)
    says("one look with no method is refused", line, "names no method")
    says("nor is a look a method", {**line, "method": "looking"}, "names no method")
    says("nobody named is refused", {**counts, "by": ""}, "who settled it")
    says("no words of evidence is refused", {**counts, "evidence": []}, "who settled it")
    check("a bar moved is refused", why({**counts, "rows": OFF}) is None, False)
    says("counts that are not printed settle nothing", counts, "print no count", lists=[CLUES, BARE])
    says("a light with no clue is refused", counts, "no clue is typed", lists=[dict(list(CLUES.items())[1:])])
    says("numbers off the lights are refused", {**counts, "numbers": [[1, 5, 5]]}, "printed numbers")

    px = {**line, "method": "picture", "file": measured("px.json", ROWS)}
    check("bars as measured are settled with no count", why(px, [BARE]), None)
    says("evidence that is not there is refused", {**px, "file": "none.json"}, "is not there")
    off = {**px, "file": measured("off.json", OFF)}
    says("a side the picture differs on needs a count", off, "no printed count", lists=[BARE])
    check("and stands by one", why(off, [CLUES]), None)
    says("another picture is refused", {**px, "file": measured("else.json", ["." * 12] * 12)}, "as measured")

    (at / "look.png").write_bytes(b"\x89PNG\r\n")
    solution = {**line, "method": "solution", "file": grid("solution.grid", ROWS), "look": "look.png"}
    check("the printed solution's grid settles it", why(solution, [BARE]), None)
    says("another solution does not", {**solution, "file": grid("s2.grid", OFF)}, "printed solution", lists=[BARE])
    says("a solution nobody can look at is refused", {**solution, "look": None}, "is not there", lists=[BARE])
    says("a reader's own file is no solution", solution, "own typing", lists=[BARE], readers=[at / "solution.grid"])

    both = {**line, "method": "readings", "files": [grid("a.grid", ROWS), grid("b.grid", OFF)], "look": "look.png"}
    check("two readings that differed are settled by a look", why(both, [BARE]), None)
    check("two that are both the rows settle them with no look and no count",
          why({**both, "files": [grid("c.grid", ROWS), "a.grid"], "look": None}, [BARE]), None)
    says("two alike that are not the rows do not", {**both, "files": [grid("d.grid", OFF), "b.grid"]}, "do not differ", lists=[BARE])
    says("one is not two", {**both, "files": ["a.grid", "a.grid"]}, "two readings", lists=[BARE])
    says("a look is a picture", {**both, "look": "a.grid"}, "no picture", lists=[BARE])
    check("what neither reads is refused",
          "neither reading" in (sg.by_readings(flipped(6, 9), [at / "a.grid", at / "b.grid"], at / "look.png") or ""), True)

    (at / "g.jsonl").write_text("".join(json.dumps(r) + "\n" for r in (
        {"id": "a", "rows": ROWS, "settled": True, "settled_by": "looking", "evidence": ["looked at"]},
        {"id": "b", "rows": ROWS, "settled": False},
        {"id": "c", "rows": ROWS, "settled": True, "settled_by": "logic", "evidence": ["x"]})))
    check("an open grid is no line, and logic is the counts",
          {k: v.get("method") for k, v in sg.settled_lines([at / "g.jsonl"]).items()}, {"a": None, "c": "counts"})

    dirs = {r: at / r for r in ("opus", "sonnet")}
    for d in dirs.values():
        d.mkdir()
        (d / "p.txt").write_text("A 1 A clue (4)\n")
        (d / "p.grid").write_text("\n".join(ROWS) + "\n")
    check("two readers who agree to the byte are two", sg.one_typing(dirs, "p"), None)
    for d in dirs.values():
        (d / "p.numbers").write_text("1 0 0\n")
    check("one grid and numbers file under both names is asked for its source",
          "--grids" in (sg.one_typing(dirs, "p") or ""), True)
    check("unless the grid is settled another way", sg.one_typing(dirs, "p", settled=True), None)
    for name, d in dirs.items():
        (d / "p.answer.json").write_text(json.dumps({"model": name, "text": "{}", "cost": 1}))
    check("each reader's own answer shows two", sg.one_typing(dirs, "p"), None)
    (dirs["sonnet"] / "p.answer.json").write_bytes((dirs["opus"] / "p.answer.json").read_bytes())
    check("the same answer twice shows one", "answer of their own" in (sg.one_typing(dirs, "p") or ""), True)
    (dirs["sonnet"] / "p.txt").unlink()
    os.link(dirs["opus"] / "p.txt", dirs["sonnet"] / "p.txt")
    check("a linked clue file is one typing, settled grid or not",
          "one file" in (sg.one_typing(dirs, "p", settled=True) or ""), True)

GAP = ["...", "..#", "#.."]
FIRST = {(0, 0): 1, (0, 1): 2}
check("a run of two at no printed number is no light", sorted(sg.lights_named(GAP, FIRST) or ()),
      ["1-across", "1-down", "2-down"])
check("a longer one at no printed number is asked for", sg.lights_named(GAP, {(0, 0): 1}), None)

PLAIN = ["..."] * 3
RUNS = sg.lights_named(PLAIN, {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5})
TURNS = {"bent": [[[0, 0], [0, 2], [2, 2]]]}
PATH = [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]
check("a light that turns a corner is its two runs", sg.bent_lights(TURNS, PLAIN, RUNS, {"4-across"}), ([PATH], None))
check("they are named by their first squares", sg.legs([PATH[::-1]]), {((0, 0), "across"), ((0, 2), "down")})
OPEN = ["...", ".#.", "..."]
SIDES = {"1-across": [(0, 0), (0, 1), (0, 2)], "1-down": [(0, 0), (1, 0), (2, 0)], "2-down": [(0, 2), (1, 2), (2, 2)], "3-across": [(2, 0), (2, 1), (2, 2)]}
RING = [[0, 2], [2, 2], [2, 0], [0, 0], [0, 1]]
ROUND = [(0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0), (0, 0), (0, 1)]
check("a light all the way round ends beside its first square", sg.bent_lights({"bent": [RING]}, OPEN, SIDES, ()), ([ROUND], None))
check("its last leg is still the whole run", sg.legs([ROUND]), {((0, 0), "across"), ((0, 0), "down"), ((0, 2), "down"), ((2, 0), "across")})
for what, rows, bent, clued, why in (
        ("one that stops beside another square than its first is a part of a run", PLAIN, [[1, 2], [2, 2], [2, 0], [0, 0], [0, 1]], (), "no whole run"),
        ("the run a ring ends in has no clue", OPEN, RING, {"1-across"}, "a clued light"),
        ("nor is it the ring's own first leg", OPEN, [[0, 0], [0, 2], [2, 2], [2, 0], [1, 0]], {"1-down"}, "a clued light")):
    check(what, why in (sg.bent_lights({"bent": [bent]}, rows, SIDES, clued)[1] or ""), True)
for what, bent, clued, why in (
        ("no clue may be for one of its runs", TURNS["bent"], {"3-down"}, "a clued light"),
        ("a leg is a whole run", [[[0, 0], [0, 1], [2, 1]]], (), "no whole run"),
        ("a run is in one light", TURNS["bent"] + [[[2, 0], [2, 2], [0, 2]]], (), "in two lights"),
        ("a leg is straight", [[[0, 0], [2, 2], [2, 0]]], (), "no straight leg"),
        ("a straight light is not bent", [[[0, 0], [0, 2]]], (), "turns no corner")):
    check(what, why in (sg.bent_lights({"bent": bent}, PLAIN, RUNS, clued)[1] or ""), True)

# Listener 3259: no clue names a light, so two models' own typings and the page's word on its lights are all there is to try
with tempfile.TemporaryDirectory() as tmp:
    at = Path(tmp)
    LOOSE = [{"clue": {"text": "a clue", "enumeration": str(len(cells))}} for cells in reconstruct_grid.light_cells(ROWS).values()]

    def reader(name, model, rows=ROWS):
        """The .grid of one of the page's readers, with the answer.json that says which model it was."""
        (at / name).mkdir(exist_ok=True)
        (at / name / "listener-1.grid").write_text("\n".join(rows) + "\n")
        (at / name / "listener-1.answer.json").write_text(json.dumps({"model": model}))
        return at / name / "listener-1.grid"

    two = [reader("a", "claude-opus-5-6"), reader("b", "claude-sonnet-5-6")]
    line = {"id": "listener-1", "rows": ROWS, "by": "opus", "evidence": ["seen"], "folder": at, "method": "readings",
            "files": ["a/listener-1.grid", "b/listener-1.grid"]}

    def bare(own=line, readers=two, preamble="", loose=LOOSE):
        return sg.checked(own, [{}, {}], readers, preamble, loose=loose)[1] or "taken"
    check("two models' alike grids whose lights the loose counts fill settle a page of loose clues", bare(), "taken")
    longer = [{"clue": {"text": "a clue", "enumeration": "99"}}, *LOOSE[1:]]
    check("not where a count is no light's", "no typed clues to be tried by:" in bare(loose=longer), True)
    check("nor where nothing counts the lights", "nothing the page says counts its lights" in bare(loose=[{"clue": {"text": "a clue"}}]), True)
    sums = [{"clue": {"text": f"{n}{way[0].upper()} SUM"}} for n, way in reconstruct_grid.light_cells(ROWS)]
    check("or whose loose lines name every light", bare(loose=sums), "taken")
    check("not where they leave one out", "nothing the page says counts its lights" in bare(loose=sums[1:]), True)
    check("nor where they name one the grid has not", "nothing the page says counts its lights" in bare(loose=[*sums, {"clue": {"text": "99A SUM"}}]), True)
    small = [{"clue": {"text": item["clue"]["text"].replace("A SUM", "a sum").replace("D SUM", "d sum")}} for item in sums]
    check("lights named in small letters (Listener 4101's \"13a\") count the same", bare(loose=small), "taken")
    check("one left out is said", "these are in one alone: " + small[0]["clue"]["text"].split()[0] in bare(loose=small[1:]), True)
    other = ["".join("." if ch in "rb+" else ch for ch in row) for row in ROWS]
    check("and a grid with its bars altered is refused", "nothing the page says counts its lights" in bare(
        {**line, "rows": other}, [reader("c", "claude-opus-5-6", other), reader("d", "claude-sonnet-5-6", other)], loose=small), True)
    each = "Each of the 18 clues below is two clues run together, one to an across light and a down light."
    check("nor where the page has other lights than its preamble counts", "18 across lights and 20 down" in bare(preamble=each), True)
    NO_TWO = "no two readers of different models typed it"
    check("nor on one reader", NO_TWO in bare(readers=two[:1]), True)
    check("nor by another method", bare({**line, "method": "counts"}), "held: the settled grid has no typed clues to be tried by")
    reader("b", "claude-opus-5-6")
    check("nor on two of one model", NO_TWO in bare(), True)
    reader("b", "claude-sonnet-5-6", flipped(0, 6))
    check("nor where one typed another grid", NO_TWO in bare(), True)

# Listener 4101: clues that are lists of its lights name 45 of the 54, and the page says nothing of the rest. Its solution, printed on a later
# page and typed there by two others, holds every bar; the twelve below each pass every other check.
PRIMES = ["b.rbr.br.", "..+..r...", "rb.rbbrbb", "b.rbr.br.", "..+..+..b", "+b.+br.b.", ".r..r.br.", "..+..+..b", "r..r.r..."]
NOT_NAMED = {(2, "down"), (10, "down"), (12, "across"), (20, "across"), (20, "down"), (21, "down"), (29, "down"), (32, "across"), (44, "across")}
SLIPS = [(1, 4, "b"), (2, 2, "b"), (3, 3, "r"), (3, 4, "b"), (4, 6, "b"), (4, 7, "r"), (4, 8, "r"), (5, 8, "b"), (7, 1, "r"), (7, 6, "b"), (8, 6, "b"),
         (9, 8, "r")]


def turned(rows, row, col, side):
    """`rows` with the bar on one side of a square, both counted from 1, put in or taken out."""
    have = {".": "", "+": "rb"}.get(rows[row - 1][col - 1], rows[row - 1][col - 1])
    now = {"": ".", "r": "r", "b": "b", "br": "+"}["".join(sorted(set(have) ^ {side}))]
    return [r if y != row - 1 else r[:col - 1] + now + r[col:] for y, r in enumerate(rows)]


with tempfile.TemporaryDirectory() as tmp:
    at = Path(tmp)
    (at / "look.png").write_bytes(b"\x89PNG")

    def typing(name, agent, rows, heading="Solution to Listener Crossword No 4101", said=None):
        (at / name).mkdir(exist_ok=True)
        (at / name / "listener-4101.grid").write_text("\n".join(rows) + "\n")
        text = f"listener-4101\nheading: {heading}\n```\n" + "\n".join(said or rows) + "\n```"
        (at / name / "listener-4101.answer.json").write_text(json.dumps({"model": f"model {name}", "agent": agent, "text": text}))
        return f"{name}/listener-4101.grid"

    named = [{"clue": {"text": f"{n}{way[0]}"}} for n, way in reconstruct_grid.light_cells(PRIMES) if (n, way) not in NOT_NAMED]
    check("the lists name 45 lights", len(named), 45)

    def primes(rows=PRIMES, look="look.png", files=("c", "d"), loose=named, printed=True):
        mine = [typing("a", "one", rows), typing("b", "two", rows)]
        line = {"id": "listener-4101", "rows": rows, "by": "opus", "evidence": ["seen"], "folder": at, "method": "readings", "files": mine}
        if printed:
            line["printed"] = {"files": [f"{f}/listener-4101.grid" for f in files], "look": look}
        return sg.checked(line, [{}, {}], [at / f for f in mine], "", loose=loose)[1] or "taken"

    def solution(**kw):
        typing("c", "three", PRIMES)
        typing("d", **{"agent": "four", "rows": PRIMES, **kw})

    solution()
    check("with no printed solution it is held", "these are in one alone" in primes(printed=False), True)
    check("its printed solution, typed by two others, proves it", primes(), "taken")
    for row, col, side in SLIPS:
        check(f"a grid with the bar at {row}, {col}, {side} turned is refused by it",
              f"it differs at row {row} column {col}" in primes(turned(PRIMES, row, col, side)), True)
    check("a clue that names a light it has not is refused still", "these are in one alone" in primes(loose=[*named, {"clue": {"text": "50a"}}]), True)
    check("one typing twice is not two", "it takes two typings" in primes(files=("c", "c")), True)
    check("a page's own reader is no other", "apart from each other" in primes(files=("a", "c")), True)
    check("the look is a picture", "no picture" in primes(look="c/listener-4101.grid"), True)
    for what, want, kw in (("one agent twice", "apart from each other", {"agent": "three"}), ("one with no agent", "names its agent", {"agent": None}),
                           ("a solution under another number", "puzzle's number", {"heading": "Solution to No 4100"}),
                           ("rows its reader did not answer", "not what its reader answered", {"said": turned(PRIMES, 1, 4, "b")}),
                           ("two typings that differ", "it differs at row 9 column 8", {"rows": turned(PRIMES, 9, 8, "r")}),
                           ("a grid of another size", "another size", {"rows": PRIMES[:8]})):
        solution(**kw)
        check(f"{what} proves nothing", want in primes(), True)

for pair, order in (("x\u03b2", "\u03b2 x"), ("aB", "B a"), ("Ab", "A b")):
    check(f"a square's two letters, {order}", " ".join(sorted(pair, key=sg.down_last)), order)

# a light that goes on into a second line, taken only where the page says so (Times 2,180)
SAYS = "[N.B.—It will be seen that some of the solutions are continued into a second line.]"
FIRST = {"1-across": [(0, 2), (0, 3), (0, 4)], "3-across": [(2, 0), (2, 1)], "r1-across": [(1, 0), (1, 1)]}
LISTS = [{"1-across": ("Liar !", "3,2"), "3-across": ("Repair", "2")}]
check("one run that fits is taken", sg.second_lines(FIRST, LISTS, SAYS, 5), {"1-across": [(1, 0), (1, 1)]})
check("not without the page's word", sg.second_lines(FIRST, LISTS, "", 5), None)
check("not where two runs fit", sg.second_lines({**FIRST, "r2-across": [(2, 0), (2, 1)]}, LISTS, SAYS, 5), None)
check("not where a run is left over", sg.second_lines({**FIRST, "r2-across": [(3, 0), (3, 1), (3, 2)]}, LISTS, SAYS, 5), None)
check("not where the lists' counts differ", sg.second_lines(FIRST, [*LISTS, {"1-across": ("Liar !", "3,3")}], SAYS, 5), None)
check("not from short of the right edge", sg.second_lines(FIRST, LISTS, SAYS, 6), None)
check("not to a run three rows down", sg.second_lines({**FIRST, "r1-across": [(3, 0), (3, 1)]}, LISTS, SAYS, 5), None)

WRAPPED = {"id": "times-1", "dimensions": {"cols": 5, "rows": 5}, "lightPaths": "line", "preamble": SAYS,
           "squareLabels": [["", "", "1", "", ""], *([""] * 5 for _ in range(4))],
           "entries": [{"number": 1, "direction": "across", "position": {"x": 2, "y": 0}, "length": 5,
                        "cells": [{"x": x, "y": y} for x, y in ((2, 0), (3, 0), (4, 0), (0, 2), (1, 2))],
                        "clue": {"text": "Liar !", "enumeration": "3,2"}}]}


def path_faults(puzzle):
    flags = []
    puzzle_integrity.check_paths(puzzle, flags)
    return [why for _, _, why in flags if "neighbour" in why or "step" in why or "next" in why]


check("such a light is a path", path_faults(WRAPPED), [])
check("and none without the page's word", len(path_faults({**WRAPPED, "preamble": ""})), 1)

with tempfile.TemporaryDirectory() as tmp:
    typed_grid = Path(tmp, "listener-0.grid")
    check("a reader who typed no grid has no rows", sg.rows_in(typed_grid), None)
    typed_grid.write_text("r.\n.b\n", encoding="utf-8")
    check("one who typed one has its rows", sg.rows_in(typed_grid), ["r.", ".b"])

TOOL = Path(sg.__file__).with_name("code_pins.py")
before = TOOL.read_bytes()
shown = subprocess.run([sys.executable, TOOL, "--print"], capture_output=True, text=True, check=True).stdout
check("the pins are printed", dict(row.split("\t") for row in shown.splitlines()), code_pins.STANDS)
check("and not changed", TOOL.read_bytes() == before, True)

sys.exit(len(fails))
