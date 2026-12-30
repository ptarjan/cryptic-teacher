"""The made-up puzzles of tests/data/art_examples.json: a grid, or a round board, with artwork as a page might print it."""
import json
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent / "data" / "art_examples.json"


def light(number, cells, way="across"):
    (x, y), *_ = cells
    return {"number": number, "direction": way, "position": {"x": x, "y": y}, "length": len(cells), "clue": {"text": "A clue"}}


def puzzle(example):
    """A puzzle of an example's `grid` (rows of "." for a square, "#" and "o" for none), a light a run, or of its `board`."""
    if "board" in example:
        cols, rows = example["cols"], example["rows"]
        entries = [{**light(x + 1, [(x, y) for y in range(rows)], "down"),
                    "cells": [{"x": x - x % (cols // n), "y": y} for y, n in enumerate(example["board"]["rings"])]} for x in range(cols)]
        return {"id": "test-1", "dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line", "board": example["board"],
                "squareLabels": [[str(x + 1) if not y else "" for x in range(cols)] for y in range(rows)], "entries": entries, "drawn": example["drawn"]}
    grid, entries = example["grid"], []
    for y, row in enumerate(grid):
        x = 0
        while x < len(row):
            long = len(row[x:]) - len(row[x:].lstrip("."))
            if long:
                entries.append(light(len(entries) + 1, [(x + i, y) for i in range(long)]))
            x += long or 1
    out = {"id": "test-1", "dimensions": {"cols": len(grid[0]), "rows": len(grid)}, "bars": ["." * len(grid[0])] * len(grid),
           "entries": entries, "drawn": example["drawn"]}
    if any("o" in row for row in grid):
        out["blank"] = [row.replace("#", ".") for row in grid]
    return out


def examples():
    return {name: puzzle(e) for name, e in json.loads(EXAMPLES.read_text(encoding="utf-8")).items()}


def white(p):
    return {(c["x"], c["y"]) for e in p["entries"] for c in e.get("cells") or
            [{"x": e["position"]["x"] + i, "y": e["position"]["y"]} for i in range(e["length"])]}
