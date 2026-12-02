"""TWIN_CLAIM (file_archive_org_puzzles.twin_claim, in filed_number after the steady fallback; scan keys and solution_key
unchanged): a page refused "No N is already filed for D2, not D" with D earlier than D2, whose date the count gives N.
r357: Gale Independent 7 (1995-02-27 for 03-06, 1996-04-13 for 04-20, 1996-11-11, 1998-01-31 for 03-07, 1998-02-24,
2007-04-10), Gale FT 2 (1980-04-29, 1993-10-08), Gale Telegraph 1 of the 29 such rows in the three papers (the rest are
correct refusals: the later page is the repeat, or the neighbours do not run).
Cause: two pages print the same No N (title and the solution heading of the issue before). The filed one stands for the later
day (a page of 1998-03-07 filed 3522, whose count is 3552; independent-3542 on 1998-02-25, one off), a number within every slack
and no lone spike (Held.steady), so the page of the true day was refused as taken. check_new_date already allows a puzzle to
move to an EARLIER date: a later issue carrying it again is the repeat, never the original.
Rule (every paper, no gate): the number filed for a later day is the earlier page's when, with it out of the series, the
filed neighbours either side of the page's day run unbroken to exactly N (implied) and those of the later day run unbroken to
another number. A broken run on either side claims nothing. The later page, read again, finds N filed for the earlier day and
stays refused as the repeat. The pairs where the later day is the one on the count (FT 1975-12-27 .. 1999-04-05, Telegraph
1978-01-26, 1983-11-04: 8 rows) and those whose runs are broken stay refused, correctly.
Due: a row of a paper with a verdict so refused, whose twin_claim holds against the series now, read before the cutoff, with no
specific fix due."""
import re

from fix_reasons import Reason

TEXT = "page refused as its number already filed for a later day, whose count gives the number to the earlier page, read again"
REREAD = "2026-12-02T07:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

REFUSED = re.compile(r"No (\d+) is already filed for (\d{4}-\d\d-\d\d), not (\d{4}-\d\d-\d\d)")


def due(row):
    import datetime
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    found = [REFUSED.search(str(v.get("refused"))) for v in row.get("verdicts") or ()
             if v.get("cause") == "number-date-mismatch"]
    found = [m for m in found if m]
    if not found:
        return False
    try:
        paper = fa.paper_of(fa.CACHE / rel)
        held = fa.held_dates(fa.filing_series(paper))
        return any(fa.twin_claim(int(n), datetime.date.fromisoformat(day), held) is not None for n, _, day in
                   (m.groups() for m in found))
    except (OSError, ValueError, KeyError, TypeError):
        return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
