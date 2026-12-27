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

That is for a puzzle still being written: its file differs from HEAD's, so its rows
ship with its commit. The redo list's rows of any other puzzle are HEAD's, whatever
the tree holds (idle_from_head): nothing will commit the tree's, and the guess below
took a row released or queued again on master for one the tree had changed or
settled (12-05: cryptic-29418's kept its old `cause`, times-14299's never came back).

The common version is not remembered anywhere, so it is found: the version of
the file, among HEAD's and the last commits that touched it, that holds all but
the fewest rows of the tree's copy (common_version). A tree that already moved
past a stale copy (HEAD at origin, the file as it was days ago) is mended the
same way. A row the tree settled stays settled even when origin changed its text
since: bringing those back would queue rows the tree's own detectors no longer
flag, every sync. A copy the merge cannot read is left as it is, its path said
on stderr."""
import functools
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gitio
import json_merge

#: How many commits that touched the file are searched for the common version.
HISTORY = 400


def git(*args):
    return gitio.out(*args, check=False)


def parse(text):
    try:
        return json.loads(text) if text.strip() else {}
    except ValueError:
        return None


def keys(x):
    """The ids a version holds: its rows', or its keys."""
    if isinstance(x, list):
        return {r.get("id") for r in x if isinstance(r, dict)}
    return set(x) if isinstance(x, dict) else set()


#: The files this run was given: the first that needs its history reads them all (commits_of).
asked = []
#: Those this run left as they were: their copies are still of an older version.
unmerged = []
_commits = {}


def commits_of(path):
    """The last HISTORY commits that touched `path`, newest first. Every file of the run is read at once, off the
    history of master's as it was kept last time (gitlog_cache) and the commits since: a shard has fewer commits than
    HISTORY, so a walk goes back to the first commit, a minute and 337 MB of reads at every sync."""
    if path not in _commits:
        found = kept_history({path, *asked})
        _commits.update(walked({path, *asked}) if found is None else found)
    return _commits[path]


#: How the history is asked for: a commit's sha, then the files it touched.
LOG = ("--format=%x00%H", "--name-only", "--no-renames")
MASTER = "refs/remotes/origin/master"


def kept_history(paths):
    """{path: the last HISTORY commits that touched it}: this tree's commits that master lacks, then master's, which
    gitlog_cache keeps for each folder of tables. None where HEAD does not stand on origin/master, or git will not say."""
    import git_ancestry
    import gitlog_cache
    found = {p: [] for p in paths}
    # A folder of shards is asked for whole, so the next run's other shards are in what is kept; a lone file by itself.
    specs = sorted({p if str(Path(p).parent) == "tools/data" else str(Path(p).parent) for p in paths})
    try:
        if not git_ancestry.is_ancestor(".", MASTER, "HEAD"):
            return None
        for spec in specs:
            args = [*LOG, "HEAD", "--", spec]
            ahead = gitio.out("log", *LOG, f"{MASTER}..HEAD", "--", spec)
            for text in (ahead, gitlog_cache.log(args, rev=MASTER)):
                sha = ""
                for line in text.splitlines():
                    if line.startswith("\0"):
                        sha = line[1:]
                    elif line in found and len(found[line]) < HISTORY:
                        found[line].append(sha)
    except (OSError, subprocess.CalledProcessError):
        return None
    return found


def walked(paths):
    """kept_history() by one walk of all of HEAD's history."""
    found = {p: [] for p in paths}
    open_ = set(found)
    with subprocess.Popen(["git", "log", *LOG, "HEAD", "--", *sorted(found)],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as log:
        sha = ""
        for line in log.stdout:
            line = line.rstrip("\n")
            if line.startswith("\0"):
                sha = line[1:]
            elif line in open_:
                found[line].append(sha)
                if len(found[line]) == HISTORY:
                    open_.discard(line)
                    if not open_:
                        break
        log.kill()
    return found


def versions(path, head):
    """The texts of `path`: HEAD's, then those of the last commits that touched it, newest first."""
    shas = commits_of(path)
    held = gitio.blobs(f"{s}:{path}" for s in shas)
    return [head, *(b.decode("utf-8", "replace") for b in held if b is not None)]


def common_version(path, head, work):
    """The version of `path` the tree's copy `work` grew from. Its copy is that
    version less the rows it settled plus the rows it added, so the version holds
    every row of the copy but the added ones: the fewest rows the copy has and
    the version lacks. A version newer than the one the copy grew from lacks rows
    origin has since removed (the copy still has them), a version older lacks rows
    added since (the copy has them too), so only the right ones, and the older
    versions that hold the same rows, come out at the fewest. Of those the oldest
    is taken: a row the copy lacks and the version holds is a row the copy
    settled, while a newer version would turn the rows origin added since into
    rows the copy settled, and they would never arrive.

    The oldest of the ties is a guess, and a wrong one for a row added after it: the copy
    lacks it (the run settled it), the old version lacks it too, so it reads as a row origin
    added, and arrives again (12-05: four `clue joined to its continuation light` rows, added
    that day, came back after their redos shipped, and the site kept hiding the new hints).
    The commit the tree sat on before this sync moved it (ORIG_HEAD, which the sync's
    `reset --keep` leaves) is the version the copy grew from, so when it ties for the
    fewest it is taken before any guess; when it holds every row of the copy none has fewer, and no
    other is read. Nor is one whose text names none of the rows it lacks, which cannot have fewer: the
    400 versions of 13 shards took a sync 12 minutes to parse, the pool standing still (2026-12-27). And none
    is read when the last sync's merge ended and the tree has only had its own commits since (merged_there): the
    copy has been that version plus the runs' rows from then on."""
    mine = keys(work)
    was = moved_from(path)
    held = parse(was) if was is not None else None
    if held is not None and (mine <= keys(held) or merged_there()):
        return was
    best, best_n = head, None
    lacked = mine - keys(held) if held is not None else set()
    plain = held is not None and all(isinstance(k, str) and json.dumps(k) == f'"{k}"' for k in lacked)
    for text in versions(path, head):
        if plain and not any(k in text for k in lacked):
            continue
        v = parse(text)
        if v is None:
            continue
        n = len(mine - keys(v))
        if best_n is None or n <= best_n:
            best, best_n = text, n
    if held is not None and (best_n is None or len(lacked) <= best_n):
        return was
    return best


#: In the tree's git folder: the commit whose tables the copies had all been merged with.
DONE = "merge-held-done"


@functools.cache
def merged_there():
    """Whether the copies were all merged with what the tree held up to ORIG_HEAD: the last merge ended, and
    every commit from there to ORIG_HEAD is the tree's own. One of origin's says the tree moved with no merge after."""
    try:
        done = Path(git("rev-parse", "--git-path", DONE).strip()).read_text().strip()
        if not done or gitio.run("merge-base", "--is-ancestor", done, "ORIG_HEAD").returncode:
            return False
        since = gitio.out("rev-list", f"{done}..ORIG_HEAD")
        return since == gitio.out("rev-list", f"{done}..ORIG_HEAD", f"^{MASTER}")
    except (OSError, AttributeError, subprocess.CalledProcessError):
        return False


def moved_from(path):
    """`path` as the commit the tree sat on before its last reset had it; None when there is none
    (a tree never moved, a file that commit lacked)."""
    sha = (git("rev-parse", "-q", "--verify", "ORIG_HEAD") or "").strip()
    return git("show", f"{sha}:{path}") if sha else None


LIST_DIR = "tools/data/shape_reannotate/"


def being_written(pids=None):
    """The ids of the puzzles, or of `pids`, whose file differs from HEAD's: a run's, not committed yet. Every
    puzzle with a row on the list is tracked, so no walk for untracked files. None when git cannot say. All of
    them is a stat of each file of the set: 20 seconds on a busy disk, so a few are asked by name."""
    of = [f":(glob)puzzles/**/{p}.json" for p in sorted(pids)] if pids is not None and len(pids) <= 200 else ["puzzles"]
    out = git("--no-optional-locks", "diff", "--name-only", "HEAD", "--", *of) if of else ""
    return None if out is None else {Path(p).stem for p in out.splitlines()}


def merge_lists(paths):
    """How many of the redo list's shards `paths` changed. The runs read-modify-write them
    under the list's lock, so this holds it. being_written() is asked inside it: a run writes
    its puzzle's file before it takes the lock to settle the rows."""
    if not paths:
        return 0
    import shape_queue
    with shape_queue.locked():
        busy = being_written()
        return 0 if busy is None else sum(merge_shard(p, busy) for p in paths)


def merge_shard(path, busy):
    """One shard: HEAD's rows, but a `busy` puzzle's as the per-row merge has them. A shard one
    side lacks holds no rows (a puzzle's first row makes it, the last one's going removes it)."""
    p = Path(path)
    work = p.read_text() if p.is_file() else "[]"
    head = git("show", f"HEAD:{path}") or "[]"
    h, w = parse(head), parse(work)
    if not isinstance(h, list) or not isinstance(w, list):
        print(f"merge_held_rows: {path} does not parse; left as it is", file=sys.stderr)
        unmerged.append(path)
        return False
    if h == w:
        return False
    merged = w
    if any(pid_of(r) in busy for r in h + w):
        merged = parse(three_way(path, head, work) or "")
        if not isinstance(merged, list):
            return False
    out = idle_from_head(h, merged, busy)
    if out == w:
        return False
    if out:
        p.parent.mkdir(parents=True, exist_ok=True)
        json_merge.write_atomic(p, "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n]\n")
    else:
        p.unlink(missing_ok=True)
    return True


def pid_of(row):
    return row["id"].partition("#")[0]


def idle_from_head(head, merged, busy):
    """`head`'s rows in its order, each `busy` puzzle's replaced by `merged`'s."""
    mine = {}
    for r in merged:
        if pid_of(r) in busy:
            mine.setdefault(pid_of(r), []).append(r)
    out = []
    for r in head:
        out += [r] if pid_of(r) not in busy else mine.pop(pid_of(r), [])
    return out + [r for rows in mine.values() for r in rows]


#: Merges of one file tried unlocked before one with the tables' lock held throughout.
TRIES = 3


def merge_file(path):
    """Merge the keyed file `path`'s working copy with HEAD's; True when it changed.

    The merge reads up to HISTORY versions, and runs file rows in the copy meanwhile: a merge
    of the copy as it had been, put over it, took those rows out (times-22276, 12-10). So it is
    put there under the tables' lock and only over the copy it merged; else it is done again."""
    import sharded_table
    for _ in range(TRIES):
        work, merged = merge_text(path)
        if merged is None:
            return False
        with sharded_table.locked():
            if text_of(path) == work:
                Path(path).parent.mkdir(parents=True, exist_ok=True)
                json_merge.write_atomic(path, merged)
                return True
    with sharded_table.locked():
        _, merged = merge_text(path)
        if merged is not None:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            json_merge.write_atomic(path, merged)
        return merged is not None


def text_of(path):
    return Path(path).read_text() if Path(path).is_file() else None


def merge_text(path):
    """(`path`'s working copy, that merged with HEAD's); the merge is None when it changes nothing."""
    import sharded_table
    head, work = git("show", f"HEAD:{path}"), text_of(path)
    table = sharded_table.sharded(sharded_table.table_of(path))
    if head is None or (work is None and not table):
        return work, None
    h, w = parse(head), {} if work is None else parse(work)
    if h is None or w is None:
        print(f"merge_held_rows: {path} does not parse; left as it is", file=sys.stderr)
        unmerged.append(path)
        return work, None
    if h == w:
        return work, None
    merged = "{}" if work is None else three_way(path, head, work)
    if merged is not None and table:
        rows = parse(merged)
        absent = {k.partition("/")[0] for k in h if work is None or k not in rows}
        rows = lost_rows_back(h, rows, being_written(absent), gone=work is None) if absent else rows
        merged = json_merge.dump_lines(rows)
    return work, None if merged is None or parse(merged) == w else merged


def lost_rows_back(head, merged, busy, gone):
    """The correction-table rows `merged`, with `head`'s rows of every puzzle no run is writing (not in
    `busy`) that the tree's copy lacks: only a run drops a row, with its puzzle's file, so any other
    absent row was lost, not settled. A shard file that is `gone` whole while it held an idle puzzle's
    rows was lost with all of them, a busy puzzle's too.

    A run on the code from before the tables' layout change deleted 211 of 360 shards (12-21); absent
    read as settled, so no sync ever brought them back, and each puzzle then written shipped without
    its rows (tls-923's 18-across)."""
    if busy is None:
        return merged
    idle = {k for k in head if k.partition("/")[0] not in busy}
    back = head if gone and idle else idle
    rows = {k: head[k] for k in back if k not in merged}
    return {**merged, **rows} if rows else merged


def three_way(path, head, work):
    """`work` merged per row with `head` from the version both started from; None when it will not merge."""
    base = common_version(path, head, parse(work))
    with tempfile.TemporaryDirectory() as d:
        o, a, b = (Path(d) / n for n in "oab")
        o.write_text(base)
        a.write_text(head)   # %A: origin's
        b.write_text(work)   # %B: the tree's, which wins a field both changed
        if json_merge.main(str(o), str(a), str(b)) != 0:
            unmerged.append(path)
            print(f"merge_held_rows: {path} would not merge; left as it is", file=sys.stderr)
            return None
        return a.read_text()


def main(paths):
    asked[:] = paths
    merged_there.cache_clear()
    unmerged.clear()
    at = git("rev-parse", "HEAD")
    n = merge_lists([p for p in paths if p.startswith(LIST_DIR)])
    n += sum(merge_file(p) for p in paths if not p.startswith(LIST_DIR))
    if n:
        print(f"sync: merged origin's rows into {n} edited data file(s)", file=sys.stderr)
    done = git("rev-parse", "--git-path", DONE)
    if at and done and not unmerged:
        json_merge.write_atomic(Path(done.strip()), at)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
