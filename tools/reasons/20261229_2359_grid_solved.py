"""GRID_SOLVED (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): r364 grid-failure census, 145 rows, 127 with a
ledger row: when the picture read fails (imageUnread: no clear split, not one connected patch, too few neighbouring white cells, only N
white cells, span R rows) the filer backsolves the grid from the clue list (ftp.rebuild_sides, picture unread). Measured on the
127: 39+7 "the search found no grid", 23 "ran out of budget", 38 "numbers [..] lost from the clue list", 8 several, rest other. Clean
filed Times lists solve from their numbers and counts alone (35 sampled 1939-59: 31 unique, 2 several, 2 budget), so what stops the
backsolve is the route, not the idea: (1) a 15x15 search that ran out of budget ended the ladder with no retry and no other side tried;
(2) a list that lost one or two numbers (a clue the readers dropped) was refused "numbers lost" before any search, though a lost
number is just a light of unknown length starting across, down or both.
Rule (general, read-time, every paper whose picture read failed, kept only when it finds exactly one grid): a backsolve search that
ran out of budget is run again with SOLVE_NODES_X times the nodes (on every side of the ladder); a list that lost up to MOST_LOST
numbers has each lost number placed as an unknown-length light across, down or both, every placement searched on each side, and the
grid stands only when every search finished and all together found exactly one. The clue list's numbers and counts must all fit;
a picture that read keeps its read, so no filed page can get worse.
Due: a row read before the cutoff, unfiled, not refused, whose verdict is pending "no grid" for budget or lost numbers, no specific
fix due."""
from fix_reasons import Reason

TEXT = "page unfiled because its grid picture was unread and the clue list's backsolve ran out of budget or lost numbers, the search run with more budget and the lost numbers placed as lights of unknown length, for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        why = str(v.get("pending") or "")
        if v.get("refused") or v.get("skip") or v.get("wrote") or not why.startswith("no grid:"):
            continue
        if "ran out of budget" in why or "lost from the clue list" in why:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
