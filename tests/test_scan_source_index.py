#!/usr/bin/env python3
# Does scan_queue.source_of, answered from its small line index, match a
# straight scan of the ledgers (the old source_of), through an appended tail,
# a torn last line, a NUL-torn line, Trove's last-row rule, a ledger that
# shrank, and a saved index picked up by a new "process"? Temp files only.
#
#     python3 tests/test_scan_source_index.py
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

tmp = tempfile.mkdtemp()
atexit.register(shutil.rmtree, tmp, True)
os.environ["SCAN_LINE_INDEX_DIR"] = os.path.join(tmp, "idx")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import scan_queue as q

arc, gale, trove = (os.path.join(tmp, n) for n in ("filed.jsonl", "gale.jsonl", "trove.jsonl"))
q.LEDGERS.clear()
q.LEDGERS.update({"archive": arc, "gale": gale, "trove": trove})


def straight(pid):
    """The old source_of: every ledger read a line at a time."""
    found = None
    for key in ("archive", "gale"):
        for line in open(q.LEDGERS[key], "rb").read().split(b"\n")[:-1]:
            if not line.strip():
                continue
            for row in q.parse_line(line):
                if any(v.get("id") == pid for v in row.get("verdicts") or ()):
                    found = ("archive", row["edition"], row)
    last = {}
    for line in open(trove, "rb").read().split(b"\n")[:-1]:
        for row in q.parse_line(line):
            last[row["article"]] = row if row.get("id") == pid else None
    for row in last.values():
        if row is not None:
            found = ("trove", row["article"], row)
    return found


def put(path, *lines, raw=b""):
    with open(path, "ab") as f:
        for ln in lines:
            f.write((ln if isinstance(ln, bytes) else json.dumps(ln).encode()) + b"\n")
        f.write(raw)


def verdicts(edition, *ids):
    return {"edition": edition, "verdicts": [{"id": i} for i in ids]}


fails = 0
PIDS = ["a-1", "a-2", "g-1", "t-1", "t-2", "none"]


def check(what):
    global fails
    for pid in PIDS:
        got, want = q.source_of(pid), straight(pid)
        if got != want:
            fails += 1
            print(f"FAIL {what}: {pid}: {got!r} != {want!r}")
            return
    print(f"ok   {what}")


put(arc, verdicts("e1", "a-1", "a-2"), verdicts("e2", "a-1"))
put(gale, verdicts("g1", "g-1", "a-2"))
put(trove, {"article": "T1", "id": "t-1"}, {"article": "T2", "id": "t-2"})
check("a cold build matches a straight scan (last matching row wins)")
assert q.source_of("a-1")[1] == "e2"
assert q.source_of("a-2")[1] == "g1"  # the gale ledger is read after the archive's

put(arc, verdicts("e3", "a-1"), raw=b'{"edition": "e4", "verdicts": [{"id": "a-1"')
check("an appended tail with a torn last line (not a row yet)")
assert q.source_of("a-1")[1] == "e3"

put(arc, raw=b'}]}\n')
check("the torn line completed")
assert q.source_of("a-1")[1] == "e4"

put(arc, b'{"edition": "e5",\x00\x00 "verdicts": [{"id": "a-2"}]}')
put(trove, {"article": "T1", "id": "other"}, {"article": "T3", "id": "t-1"})
check("a NUL-torn line, and a Trove article whose last row is another puzzle's")
assert q.source_of("a-2")[1] == "g1" and q.source_of("t-1")[1] == "T3"

# An index that is current opens the file for its stat and answers: no re-hash.
reads = []
real = q._edges
q._edges = lambda f, n: reads.append(n) or real(f, n)
q.source_of("a-1")
q._edges = real
assert not reads, reads

# A new process: no in-memory index, the saved one, then an append.
q._LINE_INDEX.clear()
check("a saved index picked up by a new process")
q._LINE_INDEX.clear()
put(gale, verdicts("g2", "g-1"))
check("a saved index plus an appended tail")
assert q.source_of("g-1")[1] == "g2"
assert any(n.startswith("scan-lines-") for n in os.listdir(os.environ["SCAN_LINE_INDEX_DIR"]))

# A ledger replaced by a shorter one: read whole again.
os.unlink(arc)
put(arc, verdicts("z", "a-1"))
check("a ledger that shrank")
assert q.source_of("a-1")[1] == "z"

os.unlink(trove)
put(trove)
check("an emptied Trove ledger")

sys.exit(1 if fails else 0)
