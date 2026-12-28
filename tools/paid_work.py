#!/usr/bin/env python3
"""Answers and hints a run was paid for that are neither live nor kept for the next run.

    python3 tools/paid_work.py [--days 3] [--keep]   # name them; exit 1 if any

A dropped run's files are copied to the salvage store (tools/puzzle_worker.sh worker_salvage), which is pruned after
14 days and which no run reads, so work found only there is as good as lost. What a cloud batch reported and never
landed is in the batch log (tools/cloud_burn.py). Each clue of either is one of:
  live   master answers it, or holds a hint or the reason for having none: its own, or another run's since;
  kept   .failed_fills holds it (tools/kept_fill.py), so the next run can start from it;
  stale  its clue has been reworded or its light redrawn since, or master no longer holds the puzzle;
  lost   none of these, which is what is named.
--keep puts the lost clues the salvage store still has into .failed_fills. They are named all the same: the job that
dropped them should have done it.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import burn_cloud
import cloud_burn
import gitio
import json_merge
import kept_fill

SALVAGE = Path(os.environ.get("SALVAGE_ROOT") or Path.home() / ".cache/cryptic-teacher/salvage")
#: The daily job runs once a day; three days leave room for two runs it missed.
DAYS = 3
KINDS = {".json": "answer", ".ann.json": "hint"}


def read(path):
    """The JSON object in `path`, {} when there is none."""
    try:
        said = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return said if isinstance(said, dict) else {}


def salvaged(since, store=SALVAGE):
    """{puzzle: {".json": {clue: answer row}, ".ann.json": {clue: hint}}} of the runs dropped after `since`, the last
    word on each clue."""
    stamp, out = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(since)), {}
    for folder in sorted(store.iterdir()) if store.is_dir() else ():
        pid = folder.name
        for run in sorted(r for r in folder.iterdir() if r.name >= stamp):
            wrote = out.setdefault(pid, {suffix: {} for suffix in KINDS})
            wrote[".json"].update({k: v for k, v in read(run / "fill.json").items()
                                   if isinstance(v, dict) and v.get("answer")})
            wrote[".ann.json"].update({k: v for k, v in read(run / f"_ann_{pid}.json").items() if v})
    return out


def held(pids, rev="origin/master"):
    """{puzzle: its file at `rev`, or its clues-only record}, for those of `pids` it holds."""
    paths = {Path(p).stem: p for p in gitio.out("ls-tree", "-r", "--name-only", rev, "clues_only/", "puzzles/",
                                                 repo=gitio.ROOT).splitlines() if p.endswith(".json")}
    want = [p for p in pids if p in paths]
    return {pid: json.loads(b) for pid, b in zip(want, gitio.blobs([f"{rev}:{paths[p]}" for p in want],
                                                                  repo=gitio.ROOT))}


def plain(text):
    return "".join(c for c in str(text).lower() if c.isalnum())


def lights(puzzle):
    """{clue: its entry}; a clues-only record has no numbers, so {} there."""
    return {f"{e['number']}-{e['direction']}": e for e in puzzle.get("entries", ())}


def fits(clue, row, suffix, puzzle):
    """Whether `row`, written for `clue`, is still about the clue `puzzle` prints there."""
    if "entries" in puzzle:
        there = [e for key, e in lights(puzzle).items() if key == clue]
    else:
        there = puzzle["clues"].get(clue.partition("-")[2], [])
    if suffix == ".json":
        size = len(plain(row["answer"]))
        return any(e.get("length") in (None, size) for e in there)
    said = row.get("def") if isinstance(row, dict) else None
    said = [said] if isinstance(said, str) else said if isinstance(said, list) else []
    texts = [plain((e.get("clue") or {}).get("text")) for e in there]
    return any(all(plain(s) in text for s in said if isinstance(s, str)) for text in texts)


def is_live(entry, suffix):
    return bool(entry.get("solution") if suffix == ".json" else entry.get("annotation") or entry.get("annotationWithheld"))


def missing(wrote, puzzle, kept):
    """({suffix: {clue: row}} of what `wrote` holds and neither `puzzle` nor `kept` does, how many of its clues are stale)."""
    out, stale, entries = {}, 0, lights(puzzle)
    for suffix, rows in wrote.items():
        for clue, row in rows.items():
            if is_live(entries.get(clue, {}), suffix) or clue in kept[suffix]:
                continue
            if fits(clue, row, suffix, puzzle):
                out.setdefault(suffix, {})[clue] = row
            else:
                stale += 1
    return out, stale


def keep(pid, lost, kept, puzzle, home):
    """Put `lost` beside what `home` keeps of `pid`, and mark it for the next run unless some of it is about other clues."""
    home.mkdir(parents=True, exist_ok=True)
    for suffix, rows in lost.items():
        merged = {**kept[suffix], **rows}
        json_merge.write_atomic(home / f"{pid}{suffix}", json.dumps(merged, ensure_ascii=False, indent=1).encode())
        kept[suffix] = merged
    if all(fits(clue, row, suffix, puzzle) for suffix, rows in kept.items() for clue, row in rows.items()
           if suffix == ".ann.json" or isinstance(row, dict) and row.get("answer")):
        kept_fill.mark(pid, home=home, said=kept_fill.digest(puzzle))


def unlanded(batches, since):
    """{puzzle: the most hints a cloud batch sent after `since` reported for it and did not land}."""
    out = {}
    for b in batches.values():
        for pid, p in b["puzzles"].items():
            if b["sent"] >= since and p["clues"] and p["outcome"] not in burn_cloud.DELIVERED:
                out[pid] = max(out.get(pid, 0), p["clues"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=float, default=DAYS)
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args(argv)
    since, home = time.time() - args.days * 86400, kept_fill.folder()
    runs, cloud = salvaged(since), unlanded(burn_cloud.batches(cloud_burn.log_rows()), since)
    puzzles, stale, said = held({*runs, *cloud}), 0, []
    for pid, puzzle in sorted(puzzles.items()):
        kept = {suffix: read(home / f"{pid}{suffix}") for suffix in KINDS}
        lost, old = missing(runs.get(pid, {}), puzzle, kept)
        stale += old
        if lost:
            what = " and ".join(f"{len(rows)} {KINDS[suffix]}{'s'[:len(rows) != 1]}" for suffix, rows in lost.items())
            if args.keep:
                keep(pid, lost, kept, puzzle, home)
            said.append(f"{pid}: {what} dropped, " + ("now kept for its next run" if args.keep else "only in the salvage store"))
        live = sum(is_live(e, ".ann.json") for e in lights(puzzle).values())
        if not lost and not old and live + len(kept[".ann.json"]) < cloud.get(pid, 0):
            said.append(f"{pid}: {cloud[pid]} hints a cloud batch reported and never landed, {live} live, none to recover")
    print("\n".join(said + [f"{len(said)} puzzle(s) with paid work neither live nor kept; {stale} clue(s) reworded since"]))
    return 1 if said else 0


if __name__ == "__main__":
    sys.exit(main())
