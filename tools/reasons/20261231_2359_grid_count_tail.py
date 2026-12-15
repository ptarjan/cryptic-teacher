"""GRID_COUNT_TAIL (write-time: puzzle_integrity.check_length, repair_fetched.pointer_tails via mechanical(); no scan key moves).
Fault (12-15, replayed on the saved readings under archiveorg-source): a linked answer's tail the reader laid with stray words and no count
of its own (the build files the light's cells as its count, clue.countFrom "grid") was held against the whole answer's count, and the
write refused: independent-6813's 27-across "August 2008" (the page's date) under 26-across "(8,6)", 6915's 25-down "14" under 8-across
"(7,5)", 3966's 23-down "...? (See 18 across)" under 18-across "(9,4)": "clue says (6) = 6, answer holds 6 alone or 14 linked".
Rule (every paper, no year gate, no threshold): a tail's count the grid gave says nothing about the group (it is its cells by construction, and
the grid-length test holds it to them), so check_length leaves it; and such a tail, under a head whose printed count fills the whole group
and not named in selfClued, files as the pointer "See N" every other tail is, never as the page's stray words. A tail with a printed count
under a head's whole count is still the defect, and so is a head whose count is wrong.
Due: the three pages above, read before REREAD (from the verdicts only)."""
from fix_reasons import Reason

TEXT = ("Page refused at the write because a linked answer's tail, laid with stray words and the grid's own count (no printed count), "
        "was held against the whole answer's count: the tail now files as the pointer it is")
REREAD = "2026-12-31T23:59:00+00:00"
PAGES = frozenset({"independent-6813", "independent-6915", "independent-3966"})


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
