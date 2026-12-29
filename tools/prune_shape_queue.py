#!/usr/bin/env python3
"""Drop the rows of tools/data/shape_reannotate.json that nothing flags now.

    python3 tools/prune_shape_queue.py            # report per reason class
    python3 tools/prune_shape_queue.py --write    # and rewrite the list

A row is stale when every detector its reason names is known and none fires on
the clue's tree as it stands (shape_queue.settled): another sweep fixed the clue
without dequeueing it, or the detector was tightened after the row was queued.
A stale row costs a model run (~4k tokens a clue) for nothing. Rows with a
reason only the model can settle (model-fixable, walkthrough, ...), clues
with no tree, and rows whose puzzle will not load are kept.
shape_queue.flagged() applies the same test, so a run skips a stale row even
before this prunes it. Loads only the queued puzzles."""
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gitio
import shape_queue as Q


def stale_ids(rs, load, bugs=None):
    """The set of row ids in `rs` that are stale; `load(pid)` gives the puzzle or None.
    A row whose clue has a length_bug is stale too (reported, never queued for the
    model); with `bugs` a dict, {row id: message} for those is filled in."""
    by_pid = collections.defaultdict(list)
    for r in rs:
        pid, _, clue = r["id"].partition("#")
        by_pid[pid].append((clue, r))
    out = set()
    for pid, items in by_pid.items():
        puzzle = load(pid)
        if not puzzle:
            continue
        entries = {Q.clue_key(e): e for e in puzzle.get("entries") or []}
        for clue, r in items:
            if clue not in entries:
                continue
            if msg := length_bug(entries[clue]):
                out.add(r["id"])
                if bugs is not None:
                    bugs[r["id"]] = msg
            elif Q.settled(entries[clue], r.get("reason", ""), puzzle):
                out.add(r["id"])
    return out


def length_bug(entry):
    """A data bug the model cannot fix: the solution's letters do not add up to the
    clue's printed enumeration ("7,4" over PARTING), or a "(11, two words)" count's
    total. Returns the message, else None. A linked answer's leader prints the whole
    group's count, so an entry with a `group` is skipped; a clue with no count at
    all is not a bug (the light's own length is the count)."""
    import enumeration
    if entry.get("group"):
        return None
    clue = entry.get("clue") or {}
    have = len(re.sub(r"[^A-Za-z]", "", entry.get("solution") or ""))
    if clue.get("enumeration"):
        want = sum(enumeration.counts(clue["enumeration"]))
    elif w := enumeration.worded(clue.get("text") or ""):
        want = w[0]
    else:
        return None
    if want != have:
        return f"{entry.get('solution')} has {have} letters, the count says {want}"
    return None


def _load(pid):
    from puzzle_io import read_puzzle_file
    from puzzle_paths import find_listed   # auto() holds one listing: a find is a stat per year folder an id
    try:
        path = find_listed(pid)
        return read_puzzle_file(path) if path else None
    except (SystemExit, OSError, ValueError, KeyError):
        return None


def removable(rs, load=_load):
    """The ids of the rows in `rs` nothing owes a redo: the stale ones and a convention series' shape rows."""
    return stale_ids(rs, load) | {r["id"] for r in rs
                                  if Q.exempt_reason(r["id"].partition("#")[0], r.get("reason", ""))}


AUTO_EVERY_S = 1800   # the planner prunes at most this often: it loads every queued puzzle


def load_committed(pid):
    """Puzzle `pid` as HEAD holds its file, not as this tree has it; None where HEAD cannot say."""
    import subprocess
    from puzzle_paths import find_listed
    try:
        path = find_listed(pid)
        if not path:
            return None
        head = subprocess.run(["git", "-C", str(path.parent), "show", f"HEAD:./{path.name}"],
                              capture_output=True, text=True, check=False)
        return json.loads(head.stdout) if head.returncode == 0 else None
    except (SystemExit, OSError, ValueError):
        return None


def auto(load=_load, stamp=None, every=AUTO_EVERY_S):
    """What the planner runs: drop the stale rows (stale_ids) and the convention-series shape
    rows (never redone, they only hid good walkthroughs), and hold the rows no redo could
    change (shape_queue.no_target_ids), in one locked rewrite. Returns the
    count dropped, or None when it ran less than `every` seconds ago (mtime of `stamp`)."""
    import os
    import time
    stamp = Path(stamp or os.path.join(os.environ.get("TMPDIR", "/tmp"), "ct-prune-shape-queue.stamp"))
    if stamp.exists() and time.time() - stamp.stat().st_mtime < every:
        return None
    stamp.touch()
    with Q.locked():
        rs = Q.load_all()
        seed_pending(rs)
        import puzzle_paths
        with puzzle_paths.listed_once():   # each series listed once, not a find a clue
            gone = removable(rs, load)
            held = Q.no_target_ids([r for r in rs if r["id"] not in gone], load)
        if gone or held:
            Q.save_all([{**r, "cause": Q.NO_TARGET_CAUSE} if r["id"] in held else r for r in rs if r["id"] not in gone])
        if gone:
            note_pending(gone)
            log_line(f"  shape redo list: pruned {len(gone)} settled rows ({len(rs) - len(gone)} left)")
    return len(gone)


def pending_path():
    import os
    return Path(os.environ.get("TMPDIR", "/tmp")) / "ct-prune-shape-pending.txt"


def note_pending(ids):
    """Remember pruned ids: the planner's prune edits the burn tree's list only, and
    own_rows.stage drops these rows from the shard's next puzzle commit (take_pending())."""
    with pending_path().open("a") as f:
        f.write("".join(f"{i}\n" for i in sorted(ids)))


def seed_pending(rs):
    """First run with no pending file: the rows HEAD holds that the tree's list `rs`
    already lost (pruned before this file existed) are pending too."""
    if pending_path().exists():
        return
    head = {r["id"] for r in Q.at_commit("HEAD") or []}
    note_pending(head - {r["id"] for r in rs})


def take_pending(rows, shard=None, load=_load):
    """The pruned ids among `rows`, HEAD's rows of one shard ("times-18"; None: the whole list), taken
    off the file: their drop is being committed, and one that is not comes back to the tree at the next
    sync and is pruned again. The other shards' ids stay for their own commits. Each is judged once more
    (removable, on the puzzle `load` gives: what the commit will hold): a row queued again since, or
    pruned by a tree with other code or files, is kept."""
    path = pending_path()
    try:
        ids = set(path.read_text().split())
    except OSError:
        return set()
    here = {i for i in ids if shard is None or Q.shard_of(i.partition("#")[0]) == shard}
    if not here:
        return set()
    path.write_text("".join(f"{i}\n" for i in sorted(ids - here)))
    mine = [r for r in rows if r["id"] in here]
    return removable(mine, load) if mine else set()


def log_line(msg):
    """The burn's pool re-plans run the planner with stderr dropped, so the prune also
    appends to the burn's own log (.prereset.log in $CT_MAIN_CHECKOUT, else this tree)
    when that file exists."""
    log = gitio.live_checkout() / ".prereset.debug.log"
    try:
        if log.is_file():
            with log.open("a") as f:
                f.write(msg + "\n")
    except OSError:
        pass


def main(argv):
    write = "--write" in argv
    with Q.locked():
        rs = Q.load_all()
        bugs = {}
        gone = stale_ids(rs, _load, bugs)
        for rid, msg in sorted(bugs.items()):
            print(f"data bug {rid}: {msg}")
        per, total = collections.Counter(), collections.Counter()
        for r in rs:
            cls = r.get("reason", "").split(":")[0]
            total[cls] += 1
            per[cls] += r["id"] in gone
        for cls, n in total.most_common():
            print(f"{cls:32} {per[cls]:5} of {n}")
        print(f"stale {len(gone)} of {len(rs)}")
        capped = Q.exhausted()
        print(f"{len(capped)} rows tried {Q.MAX_TRIES} times and still flagged (hidden, not redone): "
              + " ".join(capped[:40]) + (" ..." if len(capped) > 40 else ""))
        if write:
            Q.save_all([r for r in rs if r["id"] not in gone])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
