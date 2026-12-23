#!/usr/bin/env python3
"""Drop the relation label ("A plain synonym:", "Example:") a stored definitionFit opens with.

    python3 tools/mend_fit_labels.py                 # count, change nothing
    python3 tools/mend_fit_labels.py --write         # edit the files, commit every --batch changed files
    python3 tools/mend_fit_labels.py FILE ...        # only these puzzle files

The fix is validate_definition.drop_fit_label: the label goes only where what remains still
passes check_definition_fit with no error, so the sweep queues no puzzle for a redo and the
validator gains no refusal. Files are streamed one at a time; the sentence is replaced in the
file's own text, so nothing else in it moves. A labelled sentence left alone is counted, with
the reason (the rest would fail the check, or the sentence occurs twice in the file).
"""
import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import validate_definition as V
from json_merge import write_atomic

ROOT = Path(__file__).resolve().parent.parent


def mend_text(text):
    """(new text, changed count, Counter of why labelled sentences stayed) for one puzzle file's text."""
    try:
        puzzle = json.loads(text)
    except ValueError:
        return text, 0, Counter()
    changed, left = 0, Counter()
    for e in puzzle.get("entries", []):
        a = e.get("annotation")
        exp = a.get("explanation") if isinstance(a, dict) else None
        old = exp.get("definitionFit") if isinstance(exp, dict) else None
        if V.fit_label_dropped(old) is None:
            continue
        view = {**a, "answer": e.get("solution")}
        if not V.drop_fit_label(f"{puzzle.get('id')}#{e.get('number')}", view):
            left["rest fails check_definition_fit"] += 1
            continue
        new = view["explanation"]["definitionFit"]
        a_old, a_new = json.dumps(old, ensure_ascii=False), json.dumps(new, ensure_ascii=False)
        if text.count(a_old) != 1:
            left["sentence not unique in file text"] += 1
            continue
        text = text.replace(a_old, a_new)
        changed += 1
    return text, changed, left


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--batch", type=int, default=1500)
    args = ap.parse_args()
    files = args.files or subprocess.run(["git", "ls-files", "puzzles/*.json"], cwd=ROOT, capture_output=True,
                                         text=True, check=True).stdout.split()
    total, nfiles, left, pending = 0, 0, Counter(), []

    def commit():
        nonlocal pending
        if not pending:
            return
        subprocess.run(["git", "add", "--", *pending], cwd=ROOT, check=True)
        r = subprocess.run(["tools/push_checked.sh", "-m",
                            f"Drop the relation label from {len(pending)} files' definitionFit (mend_fit_labels)"],
                           cwd=ROOT, capture_output=True, text=True)
        print((r.stdout.strip().splitlines() or ["(no output)"])[-1], flush=True)
        if r.returncode:
            sys.exit(r.returncode)
        pending = []

    for f in files:
        p = ROOT / f
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        if ":" not in text:
            continue
        new, n, why = mend_text(text)
        left.update(why)
        if not n:
            continue
        total += n
        nfiles += 1
        if args.write:
            write_atomic(p, new)
            pending.append(f)
            if len(pending) >= args.batch:
                commit()
    if args.write:
        commit()
    print(f"{total} labels dropped in {nfiles} files; left: {dict(left)}")


if __name__ == "__main__":
    main()
