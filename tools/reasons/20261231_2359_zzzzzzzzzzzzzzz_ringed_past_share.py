"""RING_PAST (the window loop of fa._read_best_windows; read-time, no scan, solution or key reads it; any paper, any year).
Fault (12-22, 185 pages ended "no reading parses" or "nothing filed"): the ringed window is exempt from the optional share
(optional_spent) and from VLM_WINDOWS, but the loop ended at the first other window either cut off, and the title-quarters windows
are sorted ahead of the ringed one. One of them costs more than the base read, so the ringed window behind it was never read.
Those pages are Gale Telegraph 1939-45 with ACROSS in columns over the grid and DOWN in the column beside it: every window tried
stops before that column or starts under the grid, and the page is refused with "titlequarters" alone in windowsRefused.
Replay (pure calls on cached ch words, the edges between columns at the middle of each gap): of 507 refused clues-above rows, 50 had
a ringed probe cached and no ringed read; 46 of them parse both lists from the ringed columns (8 with every number from 1 up, the
rest short some that the other readers may hold), 4 do not parse.
Rule: a window the share or the cap cuts off is passed over while a ringed window stands further on. A page whose loop had no cut
window reads as before, and the ringed read is kept only if it scores better, so no page reads worse.
Due: the last full read refused "no reading parses" with a title-quarters window among windowsRefused and no ringed window: the loop
reached title quarters and tried no ringed one. Decided by the row's verdicts (a ringed window that finds no columns there costs one
probe)."""
from fix_reasons import Reason

TEXT = "Page refused after its title-quarters window with its ringed window never read, read since with the ringed window reached"
REREAD = "2026-12-22T16:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not any(
            isinstance(v, dict) and v.get("refused") and v.get("cause") == "no-reading-parses"
            and any(k in (v.get("windowsRefused") or {}) for k in fa.TITLE_QUARTERS_KINDS)
            and not any(k in (v.get("windowsRefused") or {}) for k in (fa.RING_ALT, fa.RING_RISEN))
            for v in row.get("verdicts") or ()):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.deferring_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
