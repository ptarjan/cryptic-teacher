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
runner-up MATCH_LEAD times over, was printed no later than the reprint, answers some light, and lays out the same grid (reprints.mismatch). The
reprint is then stamped source.reprintOf and folded into the original
(tools/fold_reprints.py), so the original's answers show under the Canberra
date (source.reprintedIn). A reprint that does not fold stays in
reprints_pending.json, named by fold_reprints. Two reprints of one original
(a re-run) fold one after the other.
"""
import argparse
import collections
import json
import re
import sys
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
    puzzles of `series` that answer some light."""
    index, counts = collections.defaultdict(set), {}
    for s in series:
        for path in (root / s).glob("*/*.json"):
            p = json.loads(path.read_text(encoding="utf-8"))
            if "entries" not in p or not any(e.get("solution") for e in p["entries"]):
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
    from fetch_puzzle import read_puzzle_file
    import puzzle_paths
    found = {}
    for path in sorted(canberra.glob("*/*.json")):
        c = read_puzzle_file(path)
        if only and c["id"] not in only:
            continue
        if any(e.get("solution") for e in c["entries"]) or reprints.original_of(c):
            continue
        oid = best_original(c, index, counts)
        if oid is None:
            continue
        o = read_puzzle_file(puzzle_paths.find(oid))
        if (o.get("date") or "") > c["date"] or reprints.mismatch(o, c):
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


def link(found):
    """Stamp reprintOf on each of `found` (listed pending, which the write
    path demands) and fold it. Returns the number folded."""
    import fetch_puzzle
    import fold_reprints
    import puzzle_paths
    import reprints
    folded = 0
    for ids in rounds(found):
        data = json.loads(reprints.PENDING_PATH.read_text(encoding="utf-8"))
        data["ids"] = sorted({*data["ids"], *ids})
        reprints.PENDING_PATH.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        for cid in ids:
            path = puzzle_paths.find(cid)
            c = fetch_puzzle.read_puzzle_file(path)
            c["source"] = {**c["source"], "reprintOf": found[cid]}
            fetch_puzzle.write_puzzle_file(path, c)
        before = len(reprints.pending())
        fold_reprints.main(ids)
        folded += before - len(reprints.pending())
    return folded


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("which", nargs="*", help="canberra ids; default every unanswered one")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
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
