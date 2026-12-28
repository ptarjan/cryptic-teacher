#!/usr/bin/env python3
# What puzzle_integrity.py --refused reads (tools/integrity_audit.py refused(), asked at every checkpoint commit by
# tools/unstage_unparsable.sh): git's index and the files asked about, never `ls-files -m` or `-o`, which stat the
# whole corpus. A flagged staged file is still refused, and the hook unstages nothing on the check's progress lines.
#
#     python3 tests/test_refused_index.py
import contextlib
import copy
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path
from _check import contains, fails

import integrity_audit
import puzzle_integrity
import puzzle_paths

FIXTURE = REPO / "tools" / "fixtures" / "cryptic-24447.json"


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True).stdout


def check(label, ok, got=""):
    if not ok:
        fails.append(label)
        print(f"FAIL {label} {got}", file=sys.stderr)


def refused_from_the_index():
    root = Path(tempfile.mkdtemp()).resolve()
    git(root, "init", "-q")
    puzzle_paths.PUZZLE_DIR = root / "puzzles"
    integrity_audit.CACHE = root / "cache" / "rows.sqlite"
    integrity_audit.CACHE.parent.mkdir()
    real = puzzle_integrity.read_puzzle_file(FIXTURE)
    day = date.fromisoformat(real["date"])

    def put(p):
        path = puzzle_paths.file_for(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(p))
        return path

    def sibling(number, weeks, same_clues=False):
        p = copy.deepcopy(real)
        p.update(id=f"cryptic-{number}", number=number, date=str(day + timedelta(weeks=weeks)))
        p["source"]["url"] = p["source"]["url"].replace("24447", str(number))
        if not same_clues:
            for i, e in enumerate(p["entries"]):
                if e["clue"].get("text"):
                    e["clue"]["text"] = f"Other {number} {i} " + e["clue"]["text"]
        return p

    put(real)
    other = put(sibling(24449, 2))
    gone = put(sibling(24450, 3))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "filed")
    # Since the commit, and not staged: one filed puzzle rewritten, another deleted.
    other.write_text(json.dumps(sibling(24449, 2)) + "\n")
    gone.unlink()

    asked = []
    records, run = integrity_audit._git_records, integrity_audit._git

    def traced(call):
        def one(*args):
            asked.append(args[:2])
            return call(*args)
        return one

    integrity_audit._git_records, integrity_audit._git = traced(records), traced(run)

    def refused(path):
        return puzzle_integrity.refused([str(path)], date.today())

    copied = put(sibling(24448, 1, same_clues=True))
    git(root, "add", str(copied))
    out = refused(copied)
    contains("; ".join(why for whys in out.values() for why in whys), "DUPLICATE of cryptic-24447",
             "a staged copy of a filed puzzle is refused")
    with contextlib.closing(sqlite3.connect(next(integrity_audit.CACHE.parent.glob("*.sqlite")))) as conn:
        stored = {blob for blob, in conn.execute("SELECT blob FROM rows")}
    rel = other.relative_to(root).as_posix()
    check("an edited file's row is stored under the bytes it was read from, not the index's",
          git(root, "hash-object", rel).strip() in stored and git(root, "rev-parse", f":{rel}").strip() not in stored)
    check("no listing of edited or untracked files", not [a for a in asked if a[1:] in (("-m",), ("-o",))], asked)

    clean = put(sibling(24448, 1))
    git(root, "add", str(clean))
    check("a sound staged puzzle is not refused", refused(clean) == {}, refused(clean))

    # Staged sound, then rewritten on disk as a copy: what the disk holds is judged.
    clean.write_text(json.dumps(sibling(24448, 1, same_clues=True)))
    check("an edit after staging is what is judged", list(refused(clean)) == [clean.relative_to(root).as_posix()])

    # A file asked about that was never staged is still judged.
    loose = put(sibling(24451, 4, same_clues=True))
    check("an untracked target is judged", list(refused(loose)) == [loose.relative_to(root).as_posix()])
    integrity_audit._git_records, integrity_audit._git = records, run


def hook_reads_stdout_alone():
    root = Path(tempfile.mkdtemp())
    git(root, "init", "-q")
    (root / "tools").mkdir()
    (root / "puzzles").mkdir()
    (root / "tools" / "puzzle_integrity.py").write_text(
        'import sys\nprint("puzzle_integrity: read 4000/7989 uncached puzzles", file=sys.stderr)\n')
    (root / "puzzles" / "a.json").write_text("{}")
    git(root, "add", "puzzles")
    subprocess.run(["bash", "-c", '. "$1"; ct_unstage_refused "$2"', "_", str(REPO / "tools" / "unstage_unparsable.sh"),
                    str(root)], check=True)
    staged = git(root, "diff", "--cached", "--name-only").split()
    check("progress on stderr unstages nothing", staged == ["puzzles/a.json"], staged)


hook_reads_stdout_alone()
refused_from_the_index()
sys.exit(1 if fails else 0)
