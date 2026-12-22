#!/usr/bin/env python3
"""Remove the puzzles/*.js shims (and their .gz) that the index no longer names.

A restored shim cache carries last run's shims; a puzzle deleted or renamed
since has no row in puzzles/index.json, and a clean build would not have its
shim. Run after `fetch_puzzle.py --reindex` in pages.yml, and in tests.yml by it (CT_INDEX_BESIDE,
tools/ci_corpus_index.sh), which has the index in memory.
"""
import json
import os
import pathlib


def prune(d):
    prune_named(json.loads((d / "index.json").read_text(encoding="utf-8")), d)


def prune_named(index, d=pathlib.Path("puzzles")):
    keep = {p["file"] for p in index["puzzles"] + index.get("unlisted", [])}
    # and the .gz stage_site.py made of one
    gone = [n for n in os.listdir(d) if n.endswith((".js", ".js.gz")) and n.removesuffix(".gz") not in keep]
    for name in gone:
        (d / name).unlink()
    print(f"removed {len(gone)} shim(s) no puzzle has")


if __name__ == "__main__":
    prune(pathlib.Path("puzzles"))
