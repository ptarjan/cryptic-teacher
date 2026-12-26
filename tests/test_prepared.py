#!/usr/bin/env python3
# puzzle_write.prepared() makes every mend and every refusal and writes no file; write_puzzle_file() files what it
# returns, and nothing when it refuses.
#
#     python3 tests/test_prepared.py
import copy
import json
import sys
import tempfile
from pathlib import Path

import _path  # noqa: F401  (puts tools/ on sys.path)
import puzzle_integrity
import puzzle_paths
import puzzle_write
from _check import plain as check, fails

held = json.loads((Path(__file__).resolve().parent.parent / "tools" / "fixtures" / "cryptic-24104.json").read_text(
    encoding="utf-8"))
words = held["entries"][0]["clue"]["text"]


def served():
    """The fixture as a source might serve it: a curled quote, and a clue with words marked as printed with none."""
    p = copy.deepcopy(held)
    p["entries"][0]["clue"] = {**p["entries"][0]["clue"], "text": words + " \u2019x\u2019", "missing": True}
    return p


def wrong():
    """The fixture with one answer a letter too long."""
    p = copy.deepcopy(held)
    p["entries"][0]["solution"] += "Q"
    return p


def refused(write, path):
    try:
        write(path, wrong())
    except puzzle_integrity.RefusedWrite:
        return True
    return False


with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / f"{held['id']}.json"
    # A refusal asks for the puzzles around this one: none, not the corpus.
    puzzle_paths.PUZZLE_DIR = Path(tmp) / "puzzles"
    clue = puzzle_write.prepared(path, served())["entries"][0]["clue"]
    check("prepared straightens the quotes", clue["text"] == words + " 'x'")
    check("prepared drops the mark of a clue that has its words", "missing" not in clue)
    check("prepared writes no file", not list(Path(tmp).iterdir()))
    check("prepared refuses an answer the grid cannot hold", refused(puzzle_write.prepared, path))
    check("write_puzzle_file refuses it too", refused(puzzle_write.write_puzzle_file, path))
    check("and writes nothing", not path.exists())
    want = puzzle_write.prepared(path, served())
    puzzle_write.write_puzzle_file(path, served())
    check("write_puzzle_file files what prepared returns", json.loads(path.read_text(encoding="utf-8")) == want)
sys.exit(1 if fails else 0)
