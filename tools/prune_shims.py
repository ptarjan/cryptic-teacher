#!/usr/bin/env python3
"""Remove the puzzles/*.js shims (and their .gz) that the index no longer names.

A restored shim cache carries last run's shims; a puzzle deleted or renamed
since has no row in puzzles/index.json, and a clean build would not have its
shim. Run after `fetch_puzzle.py --reindex` in pages.yml and tests.yml.
"""
import json
import pathlib


def prune(d):
    index = json.loads((d / "index.json").read_text(encoding="utf-8"))
    keep = {p["file"] for p in index["puzzles"] + index.get("unlisted", [])}
    gone = [f for f in d.glob("*.js") if f.name not in keep]
    # and the .gz stage_site.py made of one
    gone += [f for f in d.glob("*.js.gz") if f.name[:-3] not in keep]
    for f in gone:
        f.unlink()
    print(f"removed {len(gone)} shim(s) no puzzle has")


if __name__ == "__main__":
    prune(pathlib.Path("puzzles"))
