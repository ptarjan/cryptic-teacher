#!/usr/bin/env python3
"""HELD_GRID: a clue list the backsolve found no grid for lies, by its numbers and counts, on exactly one grid the paper has printed.

ftp.held_fit(parsed, grids) is a pure function: the one held grid every kept clue lies on (ftp.match), at most ftp.MOST_LOST
lights clueless; two such grids, or none, give None.

Run directly: python3 tests/test_held_grid.py
"""
import _path  # puts tools/ on sys.path
import file_trove_puzzles as ftp
import reconstruct_grid as R
from fetch_puzzle import read_puzzle_file, resolve_puzzle

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (f" {detail}" if detail and not ok else ""))
    if not ok:
        fails.append(name)


def parsed_of(puz, drop=()):
    out = {"across": [], "down": []}
    for i, e in enumerate(sorted(puz["entries"], key=lambda e: e["number"])):
        if i not in drop:
            out[e["direction"]].append({"tokens": [{e["number"]}], "text": "", "see": None, "enums": {str(e["length"])}})
    return out


a = read_puzzle_file(resolve_puzzle("cyclops-278"))
b = read_puzzle_file(resolve_puzzle("cyclops-100"))
ga, gb = tuple(R.grid_of(a)), tuple(R.grid_of(b))
pa = parsed_of(a)
check("the held grid the list lies on is taken", ftp.held_fit(pa, [ga]) == list(ga))
check("a repeated pattern is one grid", ftp.held_fit(pa, [ga, ga, ga]) == list(ga))
check("two clues lost still lie on it", ftp.held_fit(parsed_of(a, drop={1, 5}), [ga]) == list(ga))
check("a list no held grid carries is nobody's", ga == gb or ftp.held_fit(pa, [gb]) is None)
check("no held grids, no grid", ftp.held_fit(pa, []) is None)
check("two grids the list lies on are ambiguous", ga == gb or ftp.held_fit(pa, [ga, gb]) in (None, list(ga)))
if fails:
    raise SystemExit(f"FAILED: {fails}")
print("all ok")
