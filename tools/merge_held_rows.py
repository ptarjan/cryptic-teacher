#!/usr/bin/env python3
"""Bring origin's changes to a keyed data file the burn also edits in its tree.

    python3 tools/merge_held_rows.py PATH...     # in a checkout, after HEAD moved

The pre-reset backfill edits the shared keyed files in its working tree and ships
the edits with the puzzle's own commit (tools/own_rows.py): a settled row of
tools/data/shape_reannotate/<shard>.json pruned, a row marked tried, a source
correction added. Those files are therefore dirty at almost every sync, and a
sync that keeps a dirty file whole never receives the rows origin adds to it (the
redo list, 12-05: 49 live rows in the burn's copy against 443 on master).

Here the tree's copy is merged per row (tools/json_merge.py) with HEAD's version
(origin's, once the tree moved) from the version both started from. A row origin
added arrives; a row origin removed goes; a row the tree settled stays settled; a
row both changed keeps origin's changes in the fields the tree left alone and the
tree's value in a field both changed (its run is still writing it).

The common version is not remembered anywhere, so it is found: the version of
the file, among HEAD's and the last commits that touched it, that differs from the
tree's copy in the fewest rows. A tree that already moved past a stale copy (HEAD
at origin, the file as it was days ago) is mended the same way, and a copy that
is HEAD plus a run's few edits finds HEAD itself. A copy the merge cannot read
is left as it is, and its path said on stderr."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json_merge

#: How many commits that touched the file are searched for the common version.
HISTORY = 400


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def parse(text):
    try:
        return json.loads(text) if text.strip() else {}
    except ValueError:
        return None


def items(x):
    """The units a version is compared by: its rows, or the key/value pairs."""
    if isinstance(x, list):
        return {json.dumps(r, sort_keys=True) for r in x}
    if isinstance(x, dict):
        return {json.dumps([k, v], sort_keys=True) for k, v in x.items()}
    return set()


def common_version(path, head, mine):
    """The text of `path` at HEAD or a recent commit of it that is closest to `mine`."""
    best, best_d, seen = head, len(items(parse(head)) ^ mine), {head}
    shas = (git("log", f"-n{HISTORY}", "--format=%H", "HEAD", "--", path) or "").split()
    for sha in shas:
        if best_d == 0:
            break
        text = git("show", f"{sha}:{path}")
        if text is None or text in seen:
            continue
        seen.add(text)
        v = parse(text)
        if v is None:
            continue
        d = len(items(v) ^ mine)
        if d < best_d:
            best, best_d = text, d
    return best


def merge_file(path):
    """Merge `path`'s working copy with HEAD's; True when the file changed. The
    redo list's shards are read-modify-written by the runs under its lock, so
    the merge takes it too."""
    if path.startswith("tools/data/shape_reannotate/"):
        import shape_queue
        with shape_queue.locked():
            return merge_unlocked(path)
    return merge_unlocked(path)


def merge_unlocked(path):
    head = git("show", f"HEAD:{path}")
    work = Path(path).read_text() if Path(path).is_file() else None
    if head is None or work is None:
        return False
    h, w = parse(head), parse(work)
    if h is None or w is None:
        print(f"merge_held_rows: {path} does not parse; left as it is", file=sys.stderr)
        return False
    if h == w:
        return False
    base = common_version(path, head, items(w))
    with tempfile.TemporaryDirectory() as d:
        o, a, b = (Path(d) / n for n in "oab")
        o.write_text(base)
        a.write_text(head)   # %A: origin's
        b.write_text(work)   # %B: the tree's, which wins a field both changed
        if json_merge.main(str(o), str(a), str(b)) != 0:
            print(f"merge_held_rows: {path} would not merge; left as it is", file=sys.stderr)
            return False
        merged = a.read_text()
    if parse(merged) == w:
        return False
    part = Path(path).with_name(f".{Path(path).name}.merge.part")
    part.write_text(merged)
    part.replace(path)   # one step: a reader and `git add` never see half a file
    return True


def main(paths):
    n = sum(merge_file(p) for p in paths)
    if n:
        print(f"sync: merged origin's rows into {n} edited data file(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
