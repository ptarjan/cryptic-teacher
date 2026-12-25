"""Reads a request marks as blocking a puzzle's hints: slots of their own (_SlotBalancer.hint_picks).

A mark is a row of the re-read request ledger (scan_queue.REQUESTS, or the shared copy) whose "why" says WHY. It stands
until its edition is read after it, whether or not that read files. The plan's order and the slot share measure a read by
the new puzzles it may add, which such a page never does. 12-25: 80 of them stood in the plan and none had a slot.

    python3 tools/hint_slot.py mark LIST.tsv    # lines: puzzle id, tab, edition (the read unit's "rel")
"""
import json
import os
import sys

import dir_cache
import scan_queue

WHY = "hints blocked"
#: {path: (stat key, its marks)}: a ledger is read again only when its stat moves.
_SEEN = {}
#: [the stat keys the joined marks were made of, the joined marks]
_JOINED = [None, {}]


def marks_of(lines):
    """{edition: when last marked} of the marks among request ledger `lines` (bytes). A line still being appended is no row."""
    out = {}
    for line in lines:
        if WHY.encode() in line and line.endswith(b"\n"):
            for r in scan_queue.parse_line(line):
                if r.get("filer") == "archive" and WHY in (r.get("why") or ()):
                    out[r["source"]] = max(out.get(r["source"], ""), r["requestedAt"])
    return out


def marks(paths=None):
    """marks_of the request ledgers, the same dict while neither moved. Not scan_queue.requests(): the queue's own
    process would then hold every row of the lists."""
    keys, found = [], []
    for path in (scan_queue.REQUESTS, scan_queue.SHARED_REQUESTS) if paths is None else paths:
        if path is None:
            continue
        try:
            with open(dir_cache.local_copy(path), "rb") as f:
                st = os.fstat(f.fileno())
                key = (str(path), st.st_ino, st.st_size, st.st_mtime_ns)
                if _SEEN.get(path, (None,))[0] != key:
                    _SEEN[path] = (key, marks_of(f))
        except OSError:
            pass  # missing or not answering: its last reading stands
        if path in _SEEN:
            keys.append(_SEEN[path][0])
            found.append(_SEEN[path][1])
    if keys != _JOINED[0]:
        joined = {}
        for got in found:
            for rel, at in got.items():
                joined[rel] = max(joined.get(rel, ""), at)
        _JOINED[:] = [keys, joined]
    return _JOINED[1]


def slots(ceiling):
    """How many marked reads run at once in slots of their own under a unit ceiling of `ceiling`."""
    return 2 if ceiling >= 8 else 1


def marked_read(unit, marked, filers):
    """Whether `unit` is a read, by one of `filers`, of an edition in `marked`."""
    return unit.get("kind") == "read" and unit.get("paper") in filers and unit.get("rel") in marked


def mark(pairs, ledger=None):
    """Append a mark for each (puzzle id, edition) of `pairs` whose edition has none in `ledger` (REQUESTS); how many."""
    ledger = scan_queue.REQUESTS if ledger is None else ledger
    try:
        with open(ledger, "rb") as f:
            have = set(marks_of(f))
    except FileNotFoundError:
        have = set()
    rows = []
    for pid, rel in pairs:
        if rel not in have:
            have.add(rel)
            rows.append({"id": pid, "filer": "archive", "source": rel, "clues": "", "why": [WHY], "requestedAt": scan_queue.now()})
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger, "a", encoding="utf-8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows))
    return len(rows)


def main(argv):
    if len(argv) != 2 or argv[0] != "mark":
        print(__doc__, file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as f:
        pairs = [line.split() for line in f if line.strip()]
    print(f"marked {mark(pairs)} of {len(pairs)} editions in {scan_queue.REQUESTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
