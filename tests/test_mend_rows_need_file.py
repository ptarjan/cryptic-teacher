#!/usr/bin/env python3
"""A mend writes a source_clue_wrong row only for a filed puzzle; an unfiled copy's mend stands for the run alone.

    python3 tests/test_mend_rows_need_file.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fetch_puzzle
import mend_garbled_clues as mg
import puzzle_paths
import sharded_table

fails = []


def check(what, ok):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


wrote = []
sharded_table.load = lambda name, *a, **k: {}
sharded_table.update = lambda name, rows, *a, **k: wrote.append((name, dict(rows)))
puzzle_paths.find = lambda pid: Path("filed.json") if pid == "telegraph-1" else None
fetch_puzzle.SOURCE_CLUE_WRONG = {}
READERS = "ch, close-up"

mg.file_rows([("telegraph-2/24-down", "a card gam", "a card game", READERS)])
check("an unfiled copy's mend writes no row", wrote == [])
check("it is still live for the run", fetch_puzzle.SOURCE_CLUE_WRONG[("telegraph-2", "24-down")][1] == "a card game")

mg.file_rows([("telegraph-1/3-across", "a bir", "a bird", READERS), ("telegraph-2/24-down", "a card gam", "a card game", READERS)])
check("a filed puzzle's row is written, alone",
      [(n, list(r)) for n, r in wrote] == [("source_clue_wrong", ["telegraph-1/3-across"])])
sys.exit(1 if fails else 0)
