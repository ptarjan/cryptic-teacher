"""INDY_HEAD_WIDE (fa.indy_head_left wide=True, the "headwide" window): Gale Independent pages refused "no reading parses" whose
ACROSS and DOWN headings stand left of the grid, level with its top, further left than one grid's width (r339: 1994-01-08, -01-15,
-01-29, -02-26 and more; 1994-11-26's "headleft" window wanted both headings within a grid's width of the grid and cut the columns
at a grid's width + 60 px left of it). Traced on 1994-01-08: grid x 1110-1826 (716 wide), ACROSS heading x 386, DOWN x 792, the
clue columns from x 237: the headings were 724 px from the grid, over the 716 reach, so no window read the columns ("no clue words"
/ "no ACROSS and DOWN lists under the grid"); and had the headings passed, the cut (x 334) would have lost the first 100 px of
every clue's number.
General rule (no year or paper gate): after a poor default read, when the one-grid reach finds no headings, a strip up to
HEAD_WIDE_REACH (2) grid widths left of the grid is read; if it holds an ACROSS and a DOWN heading alone on their lines, left of the
grid and level with its top, and at least HEAD_WIDE_LINES (12) lines under them, the two columns are cut from the left edge of
those lines (one column pitch left of the ACROSS heading at most), the gutter where the fewest words cross. Tried as the window
"headwide" after the layout's; kept only if _read_best scores it better, so a page that files is untouched.
Read-time only: scan keys and solution_key (432a5818529a9b11) unchanged.
Due: a Gale Independent daily row whose last verdict refused "no reading parses", read before the cutoff, no specific fix due."""
from fix_reasons import Reason

TEXT = "Independent page whose ACROSS and DOWN headings stood more than a grid's width left of its grid, read from the columns there since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependent") or rel.startswith("GaleIndependentSunday") or "inputs" not in row:
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts or verdicts[-1].get("refused") != "no reading parses":
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
