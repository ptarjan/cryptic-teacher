"""scan_queue.requests(): this machine's re-read requests and the shared copy of the annotating machine's."""
import json
import os
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import provenance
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

# Puzzles held for hand correction (BY_HAND).
q.SHARED_REQUESTS = None
q.sources, q.source_of = lambda: {}, lambda i: ("archive", f"ed/{i}", {})
for derived in ("flagged_requests", "redo_requests", "vote_mended_requests", "count_left_requests"):
    setattr(q, derived, lambda: [row("a")])
asks = [("a", "glued clue"), ("a", "printedClue"), ("b", "clueCutShort")]
q.REQUESTS.write_text("".join(json.dumps({**row(i), "why": [w]}) + "\n" for i, w in asks))
whys = lambda reqs: [(r["id"], r["why"][0]) for r in reqs]
puzzle = {"id": "a", "source": {"retrievedFrom": sorted(provenance.OCR_CHANNELS)[0]}}
q.BY_HAND = tmp / "by_hand.json"
q.BY_HAND.write_text('{"a": "by hand"}')
check("a held id is not asked for", None, q.request_reread(puzzle, [("1a", "x")], ["printedClue"]))
check("a held id has no open request", [("b", "clueCutShort")], whys(q.open_requests()))
check("nor a derived one", [("b", "clueCutShort")], whys(q.all_open_requests()))
q.BY_HAND = tmp / "lifted.json"
q.BY_HAND.write_text("{}")
check("a lifted hold reopens its requests, not the glued clue one",
      [("a", "printedClue"), ("b", "clueCutShort")], whys(q.open_requests()))
q.REQUESTS.write_text(json.dumps({**row("a"), "clues": q.clue_key([("1a", "x")]), "why": ["glued clue"]}) + "\n")
check("a glued clue row does not stand for a later request of the same clues", ["printedClue"],
      (q.request_reread(puzzle, [("1a", "x")], ["printedClue"], one=True) or {}).get("why"))
# The clue gate asks after ~1,600 puzzles a plan: the lists are joined once while neither moves.
first = q._joined()
check("asked again with no list moved, the same join is handed back", True, q._joined()[0] is first[0])
check("each puzzle's rows are those of the list", {i: [r for r in q.requests() if r["id"] == i] for i in ids()}, first[1])
check("a request filed is not filed again", None, q.request_reread(puzzle, [("1a", "x")], ["printedClue"], one=True))
check("one of other clues is", True, bool(q.request_reread(puzzle, [("2d", "y")], ["printedClue"], one=True)))
check("and is in the list at once", len(first[0]) + 1, len(q.requests()))
check("every held row names a puzzle and why", True,
      all(why for why in json.loads((Path(q.__file__).parent / "data" / "reread_by_hand.json").read_text()).values()))
sys.exit(fails > 0)
