#!/usr/bin/env python3
"""Carry answers across the known reprint pairs, so no copy is cold-solved.

    python3 tools/carry_reprint_answers.py            # list what would carry
    python3 tools/carry_reprint_answers.py --write    # write it
    python3 tools/carry_reprint_answers.py book-43065 # only the pairs naming these ids
    python3 tools/carry_reprint_answers.py --unsolved --write  # every unsolved puzzle whose other print, a book's or
                                                      # a newspaper's, is found by its clues (.github/workflows/cross-check.yml)

Every pair of clue_index.REPRINTS whose two files are held, and which
reprints.mismatch() finds one grid with agreeing answers, is looked at: where
one copy is unsolved and the other answers, the unsolved copy takes the
answers (reprints.carried), the answered copy's solutions block with them, so
a model solve stays a model solve and an official key or write-up stays one.
A model-filled copy of a puzzle whose other print is published takes that
key. Nothing is deleted and no clue words or annotations change. A pair where
both answer is otherwise left as it is, and named when the copies' origins
differ so it can be settled by hand.

A pair with no REPRINTS row: --unsolved looks each puzzle with no answer up in
the clue index (clues_only.copy_of, the test by which the burn leaves it out of
its queue: prereset_plan.without_copies) and pairs it with the copy when exactly
one of the two is a book, the rule reprints.same_print goes by. 12-25: seven
newspaper and book puzzles sat with no answers beside a solved and hinted copy.
Two newspaper files alike are a rerun, or one filed under a wrong number: a
person says which, in a REPRINTS row.

A held book renamed_ids.json redirects to its other copy is always looked at,
in both modes: its reader lands on that copy, so the copy takes the book's
answers and then its hints (reprints.hinted). A hint whose clue is worded
differently stays off and the light is named, to be hinted from its own words.
"""
import argparse
import json
import sys
from pathlib import Path

import clue_index
import provenance
import puzzle_integrity
import puzzle_paths
import renamed_ids
import reprints
from puzzle_write import grade_model_fill, is_book, ungrade, write_puzzle_file
from puzzle_io import read_puzzle_file


#: A model fill and the paper's key may differ in this many lights; the key wins (reprints.MAX_DIFFERING).
MAX_DIFFERING = reprints.MAX_DIFFERING


def pairs(only=()):
    """[(id, id)] of the REPRINTS pairs, sorted, narrowed to those naming one of `only`."""
    out = sorted(tuple(sorted(p)) for p in clue_index.REPRINTS)
    return [p for p in out if not only or set(p) & set(only)]


def unsolved_ids():
    """The ids the index gives no answer at all, or not all of them (plan() reads the file)."""
    index = json.loads((puzzle_paths.PUZZLE_DIR / "index.json").read_text(encoding="utf-8"))
    return [r["id"] for r in index["puzzles"]
            if not r.get("hasSolutions") and not r.get("annotated") and not r.get("modelPartial")]


def found_pairs(ids, read=None, copies=None):
    """[(unsolved id, id of its other print)] for the `ids` that hold no answer: each puzzle whose clues are its
    own (`copies(puzzle)`: ids, default the clue index's), one of the two a book and the other not, and each
    REPRINTS partner."""
    read = read or (lambda pid: read_puzzle_file(p) if (p := puzzle_paths.find(pid)) else None)
    copies = copies or held_copies
    out = []
    for pid in ids:
        puzzle = read(pid)
        if puzzle is None or any(e.get("solution") for e in puzzle["entries"]):
            continue
        listed = [b if a == pid else a for a, b in pairs([pid])]
        out += [(pid, other) for other in listed + [c for c in copies(puzzle) if is_book(pid) != is_book(c)]]
    return out


def held_copies(puzzle):
    """Every held puzzle whose clues are `puzzle`'s, best first."""
    import clues_only
    found = []
    clues_only.copy_of(puzzle, None, lambda other: found.append(other) and False)
    return list(dict.fromkeys(found))


def redirected_pairs(only=()):
    """[(the copy readers are sent to, the hidden book)] of renamed_ids.json, narrowed to those naming one of `only`."""
    rows = renamed_ids.read()
    return [(to, old) for old, to in renamed_ids.hidden_copies(rows, lambda pid: puzzle_paths.find(pid) is not None)
            if not only or {old, to} & set(only)]


def carry_hints(prints, write=False, err=sys.stderr):
    """([(target id, source id, hints carried)], [notes]) of the (target, source) `prints`, writing each with
    `write`. The answers go first (carry()): a light with none takes no hint."""
    done, notes = [], []
    for tid, sid in prints:
        path = puzzle_paths.find(tid)
        target, source = read_puzzle_file(path), read_puzzle_file(puzzle_paths.find(sid))
        if reprints.mismatch(target, source, MAX_DIFFERING):
            continue    # carry() has named it
        new, left = reprints.hinted(target, source)
        if left:
            notes.append(f"{tid}: {', '.join(left)} left for a rewrite (not worded as in {sid})")
        if new is None or write and not write_carried(tid, sid, new, path, err):
            continue
        count = lambda p: sum(bool(e.get("annotation")) for e in p["entries"])
        done.append((tid, sid, count(new) - count(target)))
    return done, notes


def plan(only=(), found=()):
    """({target id: (source id, carried puzzle, target path)}, [notes]), of pairs(only) or, where given, of
    `found` alone (found_pairs)."""
    todo, notes = {}, []
    for a, b in found or pairs(only):
        paths = [puzzle_paths.find(i) for i in (a, b)]
        if None in paths:
            continue
        pa, pb = (read_puzzle_file(p) for p in paths)
        if why := reprints.mismatch(pa, pb, MAX_DIFFERING):
            notes.append(f"{a} / {b}: not one grid, left ({why})")
            continue
        origins = [p["solutions"]["origin"] for p in (pa, pb)]
        before = len(todo)
        for (t, s, path) in ((pa, pb, paths[0]), (pb, pa, paths[1])):
            if t["id"] in todo:
                continue
            if (new := reprints.carried(t, s)) is not None:
                todo[t["id"]] = (s["id"], new, path)
        if len(todo) == before and origins[0] != origins[1] and "unsolved" not in origins:
            notes.append(f"{a} ({origins[0]}) / {b} ({origins[1]}): both answer, origins differ, left")
    return todo, notes


def write_carried(tid, sid, new, path, err=sys.stderr, generator=None, dry_run=False):
    """Write `new`, the puzzle at `path` with the answers it takes from `sid`; False (and named on
    `err`) where the write is left: provenance findings the file did not have, or a refused write.
    A puzzle with no file yet is written by `generator` (the tool that filed its clues), and judged as
    write_puzzle_file will stamp it.

    Where a model's fill is replaced by a key (new answers published, or a model solve now
    carrying the paper's `printed` answers), the misses are graded first: the puzzle_write.grade_model_fill
    that records them and drops the annotation of each light the model had wrong."""
    # A puzzle with no file yet (a clues-only record just promoted, tools/book_keys.py) has nothing to grade
    # and no findings of its own to forgive.
    old = read_puzzle_file(path) if Path(path).exists() else None
    if old and (old.get("solutions") or {}).get("origin") == "model" and (
            new["solutions"].get("origin") == "published" or new["solutions"].get("printed")):
        grade_model_fill(new, provenance.model_answers(old), held=old)
    before = set(provenance.check(old)) if old else set()
    judged = new if old else provenance.stamp(new, generator)
    if set(provenance.check(judged)) - before:
        print(f"{tid}: provenance findings after carrying from {sid}, left: "
              f"{sorted(set(provenance.check(judged)) - before)[:3]}", file=err)
        ungrade(tid)
        return False
    try:
        write_puzzle_file(path, new, generator=generator, dry_run=dry_run)
    except puzzle_integrity.RefusedWrite as why:
        print(f"{tid}: write refused: {why}", file=err)
        return False
    finally:
        if dry_run:    # the grade was for the gate alone
            ungrade(tid)
    return True


def carry(only=(), write=False, err=sys.stderr, found=()):
    """Carry what plan(only) finds; with `write`, write each carried file.

    ([(target id, source id, origin)] carried, or only listed when not `write`,
    [notes]). A copy that cannot be written (provenance findings, a refused
    write) is named on `err` and left out of the list; the others still go."""
    todo, notes = plan(only, found) if found else plan(only)
    done = []
    for tid, (sid, new, path) in sorted(todo.items()):
        if write and not write_carried(tid, sid, new, path, err):
            continue
        done.append((tid, sid, new["solutions"]["origin"]))
    return done, notes, len(todo)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ids", nargs="*", help="only the pairs naming these ids")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--unsolved", action="store_true", help="the pairs found by clues (above), of these ids or all")
    a = ap.parse_args(argv)
    redirected = redirected_pairs(a.ids)
    if a.unsolved:
        batches = [list(dict.fromkeys(found_pairs(a.ids or unsolved_ids()) + redirected))]
    else:
        batches = [(), redirected]  # () is every REPRINTS pair
    done, notes, found = [], [], 0
    for i, batch in enumerate(batches):
        if not batch and (a.unsolved or i):
            continue
        d, n, f = carry(a.ids, a.write, found=batch)
        done, notes, found = done + d, notes + n, found + f
    hints, left = carry_hints(redirected, a.write)
    for tid, sid, origin in done:
        print(f"{tid} <- {sid} ({origin})")
    for tid, sid, n in hints:
        print(f"{tid} <- {sid} ({n} hints)")
    for n in dict.fromkeys(notes + left):
        print(n, file=sys.stderr)
    print(f"{'carried' if a.write else 'would carry'} {len(done)} of {found}, hints to {len(hints)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
