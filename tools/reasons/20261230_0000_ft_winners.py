"""FT_WINNERS_HEADING (fa.FT_WINNERS, fa.ft_winners_box; scan keys pinned by fa._FT_WINNERS_FIX, solution keys pinned).
The FT's Saturday page (1970s to 1993) prints the prize puzzle of a week before as "SOLUTION AND WINNERS" over "OF PUZZLE
No. N", its grid not under the heading (the winners' names are) but in the next column, right of it, level with it, under
the day before's solution grid. ft_headings read no such heading ("AND WINNERS" is no number), so no Saturday prize's
solution was linked from its page; 3346 (1977-04-09 leaf 13), 3380 (1977-05-21 leaf 17), 3585 (1978-02-11 leaf 15) and
3695 (1978-06-24 leaf 17) each print it so (ftcryptic-3585 had been filed with 3,383's grid off a misread heading).
Measured on those four leaves: the box ft_winners_box sets right of "WINNERS" puts read_solution's window's largest ink
on the whole grid (492-832 x 4148-4490 on 1977-04-09, and alike on the other three).
Due: an archive.org FT or Gale FT edition dated a Saturday, read (its "inputs" kept), its scan not failed, under a scan
key from before the fix: scanned again once, then read."""
import datetime

from fix_reasons import Reason

TEXT = "FT Saturday page whose prize solution heading \"SOLUTION AND WINNERS OF PUZZLE No. N\" (its grid beside it) is read since"
REREAD = "2026-12-03T20:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    row = row or {}
    scan = row.get("scan") or {}
    if "inputs" not in row or scan.get("failed") or row.get("scanKey") not in fa._FT_WINNERS_OLD:
        return False
    try:
        if datetime.date.fromisoformat(str(scan.get("date"))[:10]).weekday() != 5:
            return False
    except ValueError:
        return False
    return fa.paper_of(row.get("edition") or "").key in (fa.FT.key, fa.GALE_FT.key) \
        and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
