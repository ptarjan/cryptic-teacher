#!/usr/bin/env python3
"""The fill and hints a paid run leaves for the next one (.failed_fills/<id>.json, <id>.ann.json), and the clues they answer.

    python3 tools/kept_fill.py digest ID       # what the clues and grid of ID are now
    python3 tools/kept_fill.py mark ID [SEEN]  # mark ID's kept fill for reuse; SEEN holds the digest its run began on
    python3 tools/kept_fill.py ok ID           # 0 when the next run starts from the kept work
    python3 tools/kept_fill.py stash ID [--fill F] [--ann A] [--seen S]  # work about to be dropped
    python3 tools/kept_fill.py hints ID DEST   # copy the kept hints to DEST; 1 when none are to be reused

The mark, .failed_fills/<id>.reuse, holds a digest of what was solved: each light's place, length and clue words,
no count, answer or hint. A corrected clue or grid no longer matches it, so the next run solves afresh (the fill
file stays); corrected counts and answers do, and a repair to counts never throws a solve away. A mark whose
digest also covers the printed counts (digest(counts=True)) is honoured while those are unchanged. An empty mark
matches nothing.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import clues_only
import enumeration
import json_merge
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
    json_merge.write_atomic(target, data)


def digest(puzzle, counts=False):
    """The digest of a puzzle file's, or a clues-only record's, clues and grid; `counts` covers the clues' printed
    counts too."""
    def said_of(clue):
        return enumeration.printed(clue) if counts else enumeration.split(clue.get("text", ""))[0]
    if "entries" in puzzle:
        lights = sorted(([e.get("number"), e.get("direction"), e.get("position"), e.get("length"),
                          said_of(e["clue"])] for e in puzzle["entries"]), key=json.dumps)
    else:  # no numbers or places yet: each list's printed order is the grid's
        lights = [[direction, light.get("length"), said_of(light["clue"])]
                  for direction, listed in sorted(puzzle["clues"].items()) for light in listed]
    said = json.dumps([puzzle.get("dimensions"), lights], sort_keys=True)
    return hashlib.sha256(said.encode()).hexdigest()[:16]


def current(pid, counts=False):
    """digest() of `pid` as this tree holds it, or None when it holds no such puzzle."""
    path = puzzle_paths.find(pid)
    puzzle = json.loads(path.read_text(encoding="utf-8")) if path else clues_only.read(pid)
    return None if puzzle is None else digest(puzzle, counts)


def kept(pid):
    """Whether the next run on `pid` starts from its kept fill or hints. The puzzle is read only when a mark exists."""
    d = folder()
    try:
        marked = (d / f"{pid}.reuse").read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return False
    held = any(f.is_file() and f.stat().st_size > 0 for f in (d / f"{pid}.json", d / f"{pid}.ann.json"))
    return bool(marked) and held and (marked == current(pid) or marked == current(pid, counts=True))


def mark(pid, seen=None, home=None, said=""):
    """Mark the kept fill of `pid`. `said` is the digest of what it answers, when the caller has it. `seen` is the file a solving run's digest was written to as it began
    (tools/puzzle_worker.sh worker_annotate): master can move the puzzle under a run. Without it, the
    puzzle as it is now."""
    if not said and seen and Path(seen).is_file():
        said = Path(seen).read_text(encoding="utf-8").strip()
    said = said or current(pid)
    target = Path(home or folder()) / f"{pid}.reuse"
    if not said:
        target.unlink(missing_ok=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(said + "\n", encoding="utf-8")


def spent(pid, home=None):
    """What was kept of `pid` has landed: a later redo of its clues does not start from it. The files stay, for an audit."""
    (Path(home or folder()) / f"{pid}.reuse").unlink(missing_ok=True)


def files(pid):
    """The kept files the next run on `pid` starts from, its mark among them; none when it starts afresh."""
    return [f for f in (folder() / f"{pid}{end}" for end in (".json", ".ann.json", ".reuse")) if f.is_file()] if kept(pid) else []


def stash(pid, fill=None, ann=None, seen=None):
    """A run's work on `pid` is about to be dropped, the puzzle put back as committed: keep the fill and the
    hints of `fill` and `ann` that its file does not already hold, and mark them for the next run."""
    path = puzzle_paths.find(pid)
    entries = json.loads(path.read_text(encoding="utf-8"))["entries"] if path else []
    unanswered = not entries or any(not e.get("solution") for e in entries)
    unhinted = not entries or any(not e.get("annotation") and not e.get("annotationWithheld") for e in entries)
    held = False
    for source, suffix, wanted in ((fill, ".json", unanswered), (ann, ".ann.json", unhinted)):
        source = Path(source) if source else None
        if wanted and source and source.is_file() and source.stat().st_size:
            keep(folder(), pid, suffix, source.read_bytes())
            held = True
    if held:
        mark(pid, seen)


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
    if cmd == "stash":
        stash(pid, **{name.removeprefix("--"): value for name, value in zip(rest[::2], rest[1::2])})
        return 0
    if cmd == "hints":
        source = folder() / f"{pid}.ann.json"
        if not (source.is_file() and kept(pid)):
            return 1
        Path(rest[0]).write_bytes(source.read_bytes())
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
