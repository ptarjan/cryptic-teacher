#!/usr/bin/env python3
"""Re-merge saved readings into the held puzzle files with no page read (REFILE_SAVED).

    python3 tools/refile_saved_readings.py times-940 tls-414          # merge and write these ids
    python3 tools/refile_saved_readings.py --ids-file ids.txt --dry   # show what would change, write nothing
    python3 tools/refile_saved_readings.py --ids-file ids.txt --log changes.tsv

The saved reading of a page (<downloads>/archiveorg-source/<id>.json, the raw copy edition_commit.writer keeps when
decide() has a reading) is decided against the held file exactly as a read would: improves() lays it over the file with
keep_held_clues taking the held clues back, else mend_held() takes the clues corrected_clues() allows. Only the clue of a
light that merge changes is written (the answers, annotations of unchanged lights and everything else stay the held
file's), by fetch_puzzle.write_puzzle_file, so the write gate, errata and annotation checks are the usual ones.

Left unchanged, and listed: a saved reading that only mirrors the held clues (every clue text equal), a file another tool
filed, one on another grid than the reading, and a puzzle where a changed light's annotation would quote words the new
clue lacks (puzzle_schema / validate_annotations would refuse the pair)."""
import argparse
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import downloads
import fetch_puzzle
import file_archive_org_puzzles as fa
import puzzle_paths
import puzzle_schema


def held_path(pid):
    return puzzle_paths.find(pid)


def figures_fit(was, now):
    """Whether every figure `now` has that `was` lacks stands at its end or before "across"/"down" (a cross-reference), not ahead of words."""
    held = set(re.findall(r"\d+", was))
    for m in re.finditer(r"\d+", now):
        rest = now[m.end():].strip(" .,;:?!)\u201d\"'")
        if m.group() not in held and rest and not re.match(r"(?:across|down)\b", rest, re.I):
            return False
    return True


def merged(pid, source=None, dropped=frozenset()):
    """(held path, held file, final file, {light: (held text, new text)}, why) of one id: `final` is None when nothing changes
    or the id is left unchanged (`why` says so)."""
    path = held_path(pid)
    src = Path(source or downloads.ARCHIVE_ORG_SOURCE) / f"{pid}.json"
    if path is None or not src.exists():
        return path, None, None, {}, "no held file or no saved reading"
    old = json.loads(Path(path).read_text())
    saved = json.loads(src.read_text())
    if (old.get("source") or {}).get("acquiredBy") != fa.TOOL:
        return path, old, None, {}, "held file not this tool's"
    if fa.trove_solution_ocr.puzzle_grid(old) != fa.trove_solution_ocr.puzzle_grid(saved):
        return path, old, None, {}, "another grid"
    text = lambda e: ((e.get("clue") or {}).get("text") or "")
    held = {fa.entry_id(e): text(e) for e in old["entries"]}
    if all(held.get(fa.entry_id(e)) == text(e) for e in saved["entries"] if text(e)):
        return path, old, None, {}, "saved reading mirrors the held clues"
    puzzle = copy.deepcopy(saved)
    if fa.improves(puzzle, Path(path)):
        fa.keep_held_clues(puzzle, old)
        out = puzzle
    else:
        mended = fa.mend_held(puzzle, Path(path))
        out = mended[0] if mended else None
    if out is None:
        return path, old, None, {}, "nothing the merge takes"
    now = {fa.entry_id(e): e for e in out["entries"]}
    final = copy.deepcopy(old)
    changes = {}
    for e in final["entries"]:
        lid = fa.entry_id(e)
        n = now.get(lid)
        if n is None or not text(n) or text(n) == text(e):
            continue
        if isinstance(e.get("annotation"), dict) and not all(q in text(n) for q in fetch_puzzle.quoted(e["annotation"])):
            return path, old, None, {}, f"annotation of {lid} quotes words the new clue lacks"
        # A change of marks alone (an ellipsis, a quote, a count in the words) is no better text; a heading ahead of the clue
        # ("Down"), or a clue's number inside it that the held clue lacks, is the page's furniture.
        if fetch_puzzle.clue_words(text(n)) == fetch_puzzle.clue_words(text(e)) or fa.clue_text.heading_of(text(n).split(" ", 1)[0].upper()) \
                or not figures_fit(text(e), text(n)) or (pid, lid) in dropped:
            continue
        changes[lid] = (text(e), text(n))
        e["clue"] = copy.deepcopy(n["clue"])
    if not changes:
        return path, old, None, {}, "no clue text changes"
    errors = puzzle_schema.validate(final)
    if errors:
        return path, old, None, {}, f"schema: {errors[0]}"
    return path, old, final, changes, "changed"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--ids-file")
    ap.add_argument("--drop", help="file of 'id<TAB>light' lines: changes read by hand and refused, left as held")
    ap.add_argument("--dry", action="store_true", help="show the changes, write nothing")
    ap.add_argument("--log", help="append 'id<TAB>light<TAB>held<TAB>new' lines here")
    args = ap.parse_args()
    ids = list(args.ids)
    if args.ids_file:
        ids += [ln.strip() for ln in Path(args.ids_file).read_text().split() if ln.strip()]
    dropped = {tuple(ln.split("\t")[:2]) for ln in Path(args.drop).read_text().splitlines() if ln.strip()} if args.drop else set()
    changed = clues = 0
    left = {}
    log = open(args.log, "a") if args.log else None
    for pid in ids:
        try:
            path, _, final, changes, why = merged(pid, dropped=dropped)
        except Exception as ex:  # one id's trouble leaves the rest
            left[pid] = f"error: {ex}"
            continue
        if final is None:
            left[pid] = why
            continue
        if not args.dry:
            try:
                fetch_puzzle.write_puzzle_file(Path(path), final)
            except Exception as ex:  # the write gate refused the file: it stays as held
                left[pid] = f"write refused: {ex}"
                continue
        changed += 1
        clues += len(changes)
        for lid, (was, now) in sorted(changes.items()):
            print(f"{pid}\t{lid}\t{was}\t{now}")
            if log:
                log.write(f"{pid}\t{lid}\t{was}\t{now}\n")
    for pid, why in left.items():
        print(f"left {pid}: {why}", file=sys.stderr)
    print(f"{changed} puzzles, {clues} clues {'would change' if args.dry else 'changed'}; {len(left)} left unchanged", file=sys.stderr)


if __name__ == "__main__":
    main()
