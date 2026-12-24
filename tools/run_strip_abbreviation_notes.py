#!/usr/bin/env python3
"""The one-off Actions run of tools/strip_abbreviation_notes.py: count, or strip in
pushed batches while the burn keeps writing puzzles/.

    python3 tools/run_strip_abbreviation_notes.py count    # write nothing
    python3 tools/run_strip_abbreviation_notes.py layout   # re-indent the files the strip refuses
    python3 tools/run_strip_abbreviation_notes.py strip [series]   # commit and push in batches

Every changed puzzle is checked: it differs from what it was only by the dropped
restating notes, and validate_puzzle says the same errors and warnings of it. A
batch is stripped from a fresh origin/master; a rejected push rebases
(push_checked.sh), and a rebase conflict throws the commit away and strips the
batch again.
"""
import collections
import copy
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import annotation
import build_corpus_abbreviations as corpus
import json_merge
import puzzle_paths
import strip_abbreviation_notes
import validate_annotations

REPO = Path(__file__).resolve().parent.parent
BATCH = 2000
TRIES = 10


def only_notes_gone(was, now):
    """Whether `now` is `was` less some restating notes."""
    if isinstance(was, dict):
        if not isinstance(now, dict):
            return False
        keys = set(was)
        if "note" in keys and "note" not in now:
            if not annotation.restates_abbreviation(was):
                return False
            keys.remove("note")
        return keys == set(now) and all(only_notes_gone(was[k], now[k]) for k in keys)
    if isinstance(was, list):
        return isinstance(now, list) and len(was) == len(now) and all(map(only_notes_gone, was, now))
    return type(was) is type(now) and was == now


def findings(puzzle):
    try:
        _, errors, warnings = validate_annotations.validate_puzzle(copy.deepcopy(puzzle))
    except Exception as e:  # the same crash before and after is not this strip's
        return repr(e)
    return sorted(errors), sorted(warnings)


def look(path):
    """(path, the stripped puzzle or None, the dropped notes, why the file must not be written)."""
    raw = Path(path).read_text(encoding="utf-8")
    was = json.loads(raw)
    now = copy.deepcopy(was)
    dropped = strip_abbreviation_notes.strip_puzzle(now)
    if not dropped:
        return path, None, [], None
    why = None
    if json_merge.puzzle_text(was) != raw:
        why = "the file is not in the writers' layout"
    elif not only_notes_gone(was, now):
        why = "more than restating notes changes"
    else:
        a, b = findings(was), findings(now)
        if a != b:
            why = f"validation differs: {a} -> {b}"[:2000]
    return path, now, dropped, why


def series_of(path):
    return Path(path).parent.parent.name


def looked(files):
    annotation.abbreviation_pairs()  # built once, before the workers fork
    with multiprocessing.Pool() as pool:
        yield from pool.imap(look, files, chunksize=20)


def count():
    files = puzzle_paths.puzzle_files()
    notes, puzzles, words, refused = collections.Counter(), collections.Counter(), collections.Counter(), []
    with tempfile.TemporaryDirectory() as tmp:
        after = []
        for path, now, dropped, why in looked(files):
            if now is None:
                after.append(path)
                continue
            out = Path(tmp) / Path(path).relative_to(puzzle_paths.PUZZLE_DIR)
            out.parent.mkdir(parents=True, exist_ok=True)
            json_merge.save_puzzle(out, now)
            after.append(out)
            series = series_of(path)
            notes[series] += len(dropped)
            puzzles[series] += 1
            words.update(f"{w.lower()} {g}" for _, w, g, _ in dropped)
            if why:
                refused.append(f"{path}: {why}")
        pairs = annotation.abbreviation_pairs()
        was, now = (corpus.build(corpus.count(f, pairs)) for f in (files, after))
    lost = [(g, w, k, row[k], now.get(g, {}).get(w, {}).get(k)) for g, ws in was.items()
            for w, row in ws.items() for k in ("puzzles", "series", "setters")
            if now.get(g, {}).get(w, {}).get(k, 0) < row[k]]
    for series in sorted({series_of(f) for f in files}):
        print(f"{series}: {notes[series]} notes in {puzzles[series]} puzzles")
    print("commonest: " + ", ".join(f"{k} ({n})" for k, n in words.most_common(20)))
    print(f"corpus abbreviation pairs: {sum(map(len, was.values()))} before, {sum(map(len, now.values()))} "
          f"after, {len(lost)} counts lower {lost[:20]}")
    print(f"refused: {len(refused)}")
    for line in refused[:100]:
        print("  " + line)
    print(f"TOTAL {sum(notes.values())} notes in {sum(puzzles.values())} puzzles of {len(files)} files")


def git(*args, **how):
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, **how)


def commit_push(written, subject):
    """Commit `written` and push; whether it landed (False: a rebase conflict)."""
    git("add", "--", *written)
    trailer = subprocess.run([sys.executable, "tools/provenance.py", "trailer"], cwd=REPO,
                             capture_output=True, text=True).stdout.strip()
    os.environ["PUSH_TRIES"] = "20"
    pushed = subprocess.run(["tools/push_checked.sh", "-m", f"{subject}\n\n{trailer}".strip()], cwd=REPO,
                            capture_output=True, text=True)
    last = (pushed.stdout.strip().splitlines() or ["FAILED"])[-1]
    print(f"{subject}: {last}", flush=True)
    if last.startswith("PUSHED"):
        return True
    if "rebase conflict" not in last and "push rejected" not in last:
        sys.exit(pushed.stderr[-4000:])
    return False


def fresh():
    git("fetch", "-q", "origin", "master")
    git("reset", "-q", "--hard", "origin/master")


def commit_batch(paths):
    """Strip `paths` as origin/master now holds them and push; (notes, puzzles)."""
    for _ in range(TRIES):
        fresh()
        notes, written = 0, []
        for path, now, dropped, why in looked([p for p in paths if os.path.exists(p)]):
            if why:
                print(f"REFUSED {path}: {why}", flush=True)
            elif now is not None:
                json_merge.save_puzzle(path, now)
                notes += len(dropped)
                written.append(os.path.relpath(path, REPO))
        if not written:
            return 0, 0
        series = ", ".join(sorted({series_of(p) for p in written}))
        if commit_push(written, f"Strip abbreviation notes the table derives: {notes} notes in "
                                f"{len(written)} puzzles ({series})"):
            return notes, len(written)
    sys.exit(f"{TRIES} attempts did not land")


def noted(only=None):
    """The files holding a restating note, of the series `only` or all."""
    paths = []
    for path in puzzle_paths.puzzle_files():
        if only and series_of(path) != only:
            continue
        with open(path, encoding="utf-8") as fh:
            if strip_abbreviation_notes.strip_puzzle(json.load(fh)):
                paths.append(str(path))
    return paths


def strip(only=None):
    paths = noted(only)
    total, puzzles = 0, 0
    for i in range(0, len(paths), BATCH):
        n, p = commit_batch(paths[i:i + BATCH])
        total, puzzles = total + n, puzzles + p
    print(f"TOTAL stripped {total} notes in {puzzles} puzzles")


def exactly(text):
    """What a JSON text holds: every key in order, repeats and number types included."""
    return repr(json.loads(text, object_pairs_hook=list))


def layout():
    """Rewrite each noted file that is not in the writers' layout, its JSON unchanged."""
    paths = noted()
    for _ in range(TRIES):
        fresh()
        written = []
        for path in paths:
            raw = Path(path).read_text(encoding="utf-8")
            text = json_merge.puzzle_text(json.loads(raw))
            if text == raw:
                continue
            if exactly(text) != exactly(raw):
                print(f"REFUSED {path}: re-indenting changes its JSON")
                continue
            json_merge.write_atomic(path, text)
            written.append(os.path.relpath(path, REPO))
        print(f"{len(written)} files to re-indent: {written}")
        if not written or commit_push(written, f"Re-indent {len(written)} puzzle files to the writers' layout"):
            return
    sys.exit(f"{TRIES} attempts did not land")


if __name__ == "__main__":
    {"count": count, "layout": layout, "strip": strip}[sys.argv[1]](*sys.argv[2:])
