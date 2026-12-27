#!/usr/bin/env python3
"""Link each Canberra Times reprint to the held original it prints, and fold it.

    python3 tools/link_canberra_reprints.py             # link and fold every one found
    python3 tools/link_canberra_reprints.py --dry-run   # list the matches, write nothing
    python3 tools/link_canberra_reprints.py canberra-760203   # that id alone

The Canberra Times reprinted the London Times cryptic (to January 1982), and
tools/file_archive_org_puzzles.py --match-canberra names the original only
through an archive.org scan reading. This names it through the puzzle files
held (series REPRINTED): the original sharing the most normalised clue texts,
when it shares at least MATCH_SHARE of the smaller clue list, leads the
runner-up MATCH_LEAD times over, was printed no later than the reprint, and lays out the same grid (reprints.mismatch). The
reprint is then stamped source.reprintOf and folded into the original
(tools/fold_reprints.py), so the original's answers show under the Canberra
date (source.reprintedIn). A reprint that does not fold stays in
reprints_pending.json, named by fold_reprints. Two reprints of one original
(a re-run) fold one after the other.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The series whose puzzles Canberra reprinted and we hold with answers.
REPRINTED = ("times", "cryptic")
#: Shortest normalised clue that counts as a shared clue.
MIN_CLUE = 12
#: Share of the smaller clue list the two must share, and the best's lead.
MATCH_SHARE = 0.5
MATCH_LEAD = 2.0


def norm(text):
    return re.sub(r"[^a-z]", "", (text or "").lower())


def clue_keys(puzzle):
    return {n for e in puzzle["entries"] if len(n := norm((e.get("clue") or {}).get("text"))) >= MIN_CLUE}


def index_originals(series=REPRINTED, root=ROOT / "puzzles"):
    """({clue key: {original id}}, {original id: clue count}) over the held
    puzzles of `series`, answered or not: a puzzle is held once either way."""
    index, counts = collections.defaultdict(set), {}
    for s in series:
        for path in (root / s).glob("*/*.json"):
            p = json.loads(path.read_text(encoding="utf-8"))
            if "entries" not in p:
                continue
            keys = clue_keys(p)
            counts[p["id"]] = len(keys)
            for k in keys:
                index[k].add(p["id"])
    return index, counts


def best_original(reprint, index, counts):
    """The id of the original `reprint` prints, or None: most shared clue
    keys, MATCH_SHARE of the smaller list, MATCH_LEAD over the runner-up."""
    mine = clue_keys(reprint)
    hits = collections.Counter(oid for k in mine for oid in index.get(k, ()))
    if not hits:
        return None
    ranked = hits.most_common(2)
    oid, n = ranked[0]
    if n < MATCH_SHARE * min(len(mine), counts[oid]):
        return None
    if len(ranked) > 1 and n < MATCH_LEAD * ranked[1][1]:
        return None
    return oid


def candidates(index, counts, only=(), canberra=ROOT / "puzzles" / "canberra"):
    """{canberra id: original id} for the unanswered Canberra files with a
    sure original, printed first, on the same grid."""
    import reprints
    from puzzle_io import read_puzzle_file
    import puzzle_paths
    found = {}
    for path in sorted(canberra.glob("*/*.json")):
        c = read_puzzle_file(path)
        if only and c["id"] not in only:
            continue
        if reprints.original_of(c):
            continue
        oid = best_original(c, index, counts)
        if oid is None:
            continue
        o = read_puzzle_file(puzzle_paths.find(oid))
        if (o.get("date") or "") > c["date"] or reprints.mismatch(o, c, reprints.answer_slack(o, c)):
            continue
        found[c["id"]] = oid
    return found


def rounds(found):
    """`found` as lists of ids, no original named twice in one: re-runs fold in turn."""
    claimed = collections.defaultdict(list)
    for cid, oid in sorted(found.items()):
        claimed[oid].append(cid)
    out = []
    for k in range(max(map(len, claimed.values()), default=0)):
        out.append([ids[k] for ids in claimed.values() if len(ids) > k])
    return out


def fold_one(cid, oid):
    """Stamp reprintOf `oid` on Canberra file `cid` (listed pending, which the write path demands) and fold it,
    to the end whatever unit deadline runs. 1 when folded, 0 when fold_reprints held it (and said why)."""
    import puzzle_write
    import puzzle_io
    import fold_reprints
    import puzzle_paths
    import reprints
    deadline = os.environ.pop("CT_DEADLINE", None)
    try:
        data = json.loads(reprints.PENDING_PATH.read_text(encoding="utf-8"))
        data["ids"] = sorted({*data["ids"], cid})
        reprints.PENDING_PATH.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        path = puzzle_paths.find(cid)
        c = puzzle_io.read_puzzle_file(path)
        c["source"] = {**c["source"], "reprintOf": oid}
        puzzle_write.write_puzzle_file(path, c)
        before = len(reprints.pending())
        fold_reprints.main([cid])
        return before - len(reprints.pending())
    finally:
        if deadline is not None:
            os.environ["CT_DEADLINE"] = deadline


def folded_paths(ids, root=ROOT):
    """The tracked Canberra files, gone from the tree, that the puzzles `ids` record as their prints: what a
    commit of those puzzles carries with them (tools/puzzle_worker.sh)."""
    import puzzle_paths
    out = []
    for pid in ids:
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        for r in (json.loads(Path(path).read_text(encoding="utf-8")).get("source") or {}).get("reprintedIn") or ():
            if r["series"] != "canberra":
                continue
            rel = subprocess.run(["git", "ls-files", "--deleted", "--", f"puzzles/canberra/*/canberra-{r['number']}.json"],
                                 cwd=root, capture_output=True, text=True, check=True).stdout.split()
            out += rel
    return out


def link(found):
    """Stamp reprintOf on each of `found` (listed pending, which the write
    path demands) and fold it, one at a time. Returns the number folded.

    Under a unit's deadline (tools/budget.py) no fold starts with less time
    left than the slowest so far took: the rest are not stamped, and the unit
    says it has backlog left. A fold under way sees no deadline, so nothing it
    calls stops it half written."""
    import budget
    from unit_more import backlog_left
    folded, slowest = 0, 0
    order = [cid for ids in rounds(found) for cid in ids]
    for done, cid in enumerate(order):
        if budget.spent(slowest):
            print(f"out of time (CT_DEADLINE): {len(order) - done} of {len(order)} copies wait for the next run; "
                  f"a fold has taken up to {slowest:.0f}s", flush=True)
            backlog_left()
            break
        started = time.monotonic()
        folded += fold_one(cid, found[cid])
        slowest = max(slowest, time.monotonic() - started)
    return folded


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("which", nargs="*", help="canberra ids; default every unanswered one")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--folded", action="store_true",
                    help="print the Canberra files folded into the puzzles WHICH and not yet committed")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    if a.folded:
        for rel in folded_paths(a.which):
            print(rel)
        return 0
    index, counts = index_originals()
    found = candidates(index, counts, set(a.which))
    print(f"{len(found)} canberra files match a held original")
    if a.dry_run:
        for cid, oid in sorted(found.items()):
            print(f"{cid} reprints {oid}")
        return 0
    print(f"folded {link(found)} of {len(found)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
