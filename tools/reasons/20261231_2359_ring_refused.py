"""RING_REFUSED (fa.ring_refused, read-time in _read_best_windows; no scan, solution or key moves).
Fault (Gale Telegraph 1942-44, 12-16: 55 of the 150 most recent first-read losses were refused "no reading parses"): the clues-above layout
cuts two columns over the grid, the print has three (1943-01-06: numbered lines at x 3555, 3920, 4285; the third beside the grid, DOWN in it).
The ACROSS and DOWN headings and the numbered lines are in the cached words of both readers (ch, en5), and cut at the page's own columns
(clusters of the numbered lines' left edges) 24 of the 55 parse in both readers, 7 more in one. The ringed window (the clue block over and
right of the grid, a column to each gutter of the page's own print, ringed_columns) was tried only where window_cut or down_unread fired,
and neither does when the headings read: those pages tried only "lead".
Replay (pure calls, cached ch words standing for the probe, the grid placed from its cached image): ringed_columns gives 3 columns on 15 of
19 such 1942-44 pages (4 on 1944-08-22), none on four (1942-10-27, -11-16, -11-24 and 1944-08-17 stay refused). Its top is lifted to the ACROSS
heading (RING_LIFT_ROWS), so a title box under the heading (1943-01-06, -11) takes the cut-off first lines.
Rule (any paper, any year): a clues-above page whose default read is refused "no reading parses" and whose ringed window was not tried reads
it first of the other windows, outside the VLM and optional caps like every ringed window, kept only if it scores better; the geometry check
in ringed_columns refuses a page of another layout before reading anything.
Due: a row whose last verdict for a clues-above paper's page is refused "no reading parses" with no "ringed" in windowsRefused, read before
REREAD, no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale clues-above page refused no reading parses, its clue columns over and right of the grid read since"
REREAD = "2026-12-16T14:25:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not row.get("edition") or not fa.clues_above_page(fa.paper_of(Path(row["edition"]))) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("cause") == "no-reading-parses" and v.get("refused") and fa.RING_ALT not in (v.get("windowsRefused") or {})
               for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
