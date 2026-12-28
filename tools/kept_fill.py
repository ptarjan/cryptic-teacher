#!/usr/bin/env python3
"""The fill a withdrawn run leaves for the next one (.failed_fills/<id>.json), and the clues it answers.

    python3 tools/kept_fill.py digest ID       # what the clues and grid of ID are now
    python3 tools/kept_fill.py mark ID [SEEN]  # mark ID's kept fill for reuse; SEEN holds the digest its run began on
    python3 tools/kept_fill.py ok ID           # 0 when the next run starts from the kept fill

The mark, .failed_fills/<id>.reuse, holds a digest of what was solved: each light's place, clue and enumeration,
no answer and no hint. A corrected clue or grid no longer matches it, so the next run solves afresh (the fill
file stays); corrected answers do. An empty mark matches nothing.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import clues_only
import enumeration
import puzzle_paths


def folder():
    return Path(os.environ.get("CT_MAIN_CHECKOUT") or puzzle_paths.ROOT) / ".failed_fills"


def keep(home, pid, suffix, data):
    """Keep `data`, a file a paid run left on `pid`, as `home`/<pid><suffix>: ".json" its fill, ".ann.json" its hints,
    ".withdrawn.txt" why it took them back. A kept file holding more entries than `data` stays."""
    def entries(said):
        try:
            return len(json.loads(said))
        except (ValueError, TypeError):
            return 0
    target = Path(home) / f"{pid}{suffix}"
    if target.is_file() and suffix.endswith(".json") and entries(target.read_bytes()) > entries(data):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.parent / f".{target.name}.part"
    part.write_bytes(data)
    part.replace(target)


def digest(puzzle):
    """The digest of a puzzle file's, or a clues-only record's, clues and grid."""
    if "entries" in puzzle:
        lights = sorted(([e.get("number"), e.get("direction"), e.get("position"), e.get("length"),
                          enumeration.printed(e["clue"])] for e in puzzle["entries"]), key=json.dumps)
    else:  # no numbers or places yet: each list's printed order is the grid's
        lights = [[direction, light.get("length"), enumeration.printed(light["clue"])]
                  for direction, listed in sorted(puzzle["clues"].items()) for light in listed]
    said = json.dumps([puzzle.get("dimensions"), lights], sort_keys=True)
    return hashlib.sha256(said.encode()).hexdigest()[:16]


def current(pid):
    """digest() of `pid` as this tree holds it, or None when it holds no such puzzle."""
    path = puzzle_paths.find(pid)
    puzzle = json.loads(path.read_text(encoding="utf-8")) if path else clues_only.read(pid)
    return None if puzzle is None else digest(puzzle)


def kept(pid):
    """Whether the next run on `pid` starts from its kept fill. The puzzle is read only when a mark exists."""
    d = folder()
    try:
        marked = (d / f"{pid}.reuse").read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return False
    fill = d / f"{pid}.json"
    return bool(marked) and fill.is_file() and fill.stat().st_size > 0 and marked == current(pid)


def mark(pid, seen=None):
    """Mark the kept fill of `pid`. `seen` is the file a solving run's digest was written to as it began
    (tools/puzzle_worker.sh worker_annotate): master can move the puzzle under a run. Without it, the
    puzzle as it is now."""
    said = Path(seen).read_text(encoding="utf-8").strip() if seen and Path(seen).is_file() else ""
    said = said or current(pid)
    target = folder() / f"{pid}.reuse"
    if not said:
        target.unlink(missing_ok=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(said + "\n", encoding="utf-8")


def main(argv=None):
    cmd, pid, *rest = sys.argv[1:] if argv is None else argv
    if cmd == "digest":
        said = current(pid)
        print(said or "")
        return 0 if said else 1
    if cmd == "mark":
        mark(pid, *rest)
        return 0
    if cmd == "ok":
        return 0 if kept(pid) else 1
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
