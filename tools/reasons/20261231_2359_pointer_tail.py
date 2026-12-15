"""POINTER_TAIL (write-time: repair_fetched.prefer_pointers via mechanical(); no scan key moves).
Fault (12-15, replayed on the saved readings): a linked head's group was found by the cells its count cuts into, and a light with a clue and
count of its own that is as long as the pointer's light filled it as well: cryptic-20892's 18-down "(6,8)" CHALET BUNGALOW took 1-down WOOLPACK
"(8)" while 15-down "See 18" (BUNGALOW) stood in no group; ftcryptic-10953's 11-across "(10,3,6)" took 3-down BROWNBEAR "(5,4)" over 13-down
"See 11 across". The write refused: LENGTH on the clued light and POINTER_UNHELD on the pointer.
Rule (every paper, no year gate, no threshold): see_clue.unheld_pointers names a bare pointer in no group at a head whose group already fills its
count; when exactly one clued light of that group (words, printed count filling its cells, no pointer) can give way and the head's count still
cuts into the lights with the pointer in its place, the pointer takes the place and the light is its own answer. Otherwise nothing changes.
Due: the two pages above, read before REREAD (from the verdicts only)."""
from fix_reasons import Reason

TEXT = ("Page refused at the write because a linked head took a light with a clue of its own by length while the pointer that names it "
        "stood in no group: the pointer is now the head's tail")
REREAD = "2026-12-31T23:59:00+00:00"
PAGES = frozenset({"cryptic-20892", "ftcryptic-10953"})


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    if not any(v.get("id") in PAGES for v in row.get("verdicts") or () if isinstance(v, dict)):
        return False
    if fa.deferring_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
