#!/usr/bin/env python3
"""Which files a fetch added to its cache folder or rewrote, so only they go up as its artifact.

    cache_delta.py before FOLDER [--names]   # note what FOLDER holds, and print how many files
    cache_delta.py new FOLDER OUT            # copy into OUT what is new or rewritten since

--names: only a new file counts, not a rewritten one, and no file is read (a cache whose files
are written once). `new` writes count=N to GITHUB_OUTPUT (.github/actions/publish-cache).
"""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

#: Where `before` leaves its note for `new`, two steps of one job.
NOTE = Path("/tmp/cache-before.json")


def listing(folder, names=False):
    """{path under `folder`: md5, or None with `names`} of its files, links left out."""
    found = {}
    for here, _, files in os.walk(folder):
        for name in files:
            path = Path(here, name)
            if not path.is_symlink():
                found[path.relative_to(folder).as_posix()] = None if names else hashlib.md5(path.read_bytes()).hexdigest()
    return found


def before(folder, names=False, note=NOTE):
    Path(folder).mkdir(parents=True, exist_ok=True)
    held = listing(folder, names)
    note.write_text(json.dumps({"names": names, "files": held}), encoding="utf-8")
    return len(held)


def new(folder, out, note=NOTE):
    """Copy what `folder` holds that `before` did not note into `out`: (count, names only)."""
    was = json.loads(note.read_text(encoding="utf-8"))
    changed = [p for p, md5 in listing(folder, was["names"]).items() if p not in was["files"] or was["files"][p] != md5]
    Path(out).mkdir(parents=True, exist_ok=True)
    for path in changed:
        Path(out, path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(Path(folder, path), Path(out, path))
    return len(changed), was["names"]


def main(argv):
    if argv[:1] == ["before"] and argv[2:] in ([], ["--names"]):
        print(before(argv[1], argv[2:] == ["--names"]))
    elif argv[:1] == ["new"] and len(argv) == 3:
        count, names = new(argv[1], argv[2])
        print(f"new {'' if names else 'or changed '}cache files: {count}")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                out.write(f"count={count}\n")
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
