"""scan_queue.requests(): this machine's re-read requests and the shared copy of the annotating machine's."""
import json
import os
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import scan_queue as q

tmp = Path(tempfile.mkdtemp())
row = lambda i: {"id": i, "filer": "archive", "source": f"ed/{i}", "clues": "c", "why": ["w"], "requestedAt": "2026-12-04T00:00:00+00:00"}
write = lambda p, *ids: p.write_text("".join(json.dumps(row(i)) + "\n" for i in ids))
q.REQUESTS, q.SHARED_REQUESTS = tmp / "own.jsonl", tmp / "shared.jsonl"
ids = lambda: [r["id"] for r in q.requests()]
write(q.REQUESTS, "a", "b")
fails = 0


def check(what, want, got):
    global fails
    fails += want != got
    print("ok  " if want == got else "FAIL", what, "" if want == got else f"expected {want!r}, got {got!r}")


check("no shared copy", ["a", "b"], ids())
write(q.SHARED_REQUESTS, "b", "c")
check("the shared copy's rows this machine lacks join its own", ["a", "b", "c"], ids())
write(q.SHARED_REQUESTS, "b")
check("a copy being overwritten (shorter) keeps its last whole reading", ["a", "b", "c"], ids())
q._SHARED_KEPT.clear()
os.remove(q.SHARED_REQUESTS)
q.SHARED_REQUESTS.mkdir()
check("an unreadable copy leaves this machine's own", ["a", "b"], ids())
sys.exit(fails > 0)
