"""WEEKLY_PRIOR_WEEK (fa.filed_number / fa.weekly_prior_week_number, read-time after scan(): no scan key moves, solution_key unchanged).
r344 Gale Sunday Times "refused: No N is already filed for <date>, not <date>" (36 rows 1969-2005): about 25 of them read a title that is
the number held for exactly the week before (1982-10-10 read 2947, held for 1982-10-03, filed neighbours 2947 and 2949 either side):
the page prints the solution of the puzzle a week back ("Solution No 2947") and a reader took that heading for the title.
Rule (general, every weekly Gale paper: Sunday Times, Sunday Telegraph, Independent on Sunday): a title that is the number filed for
exactly seven days before the page, not agreed by the page's own solution heading, is that heading read for the title; the page is
the next number, n + 1, when no puzzle holds it and the filed run agrees (a neighbour after keeps n + 1 below its number by 1 to the
weeks until it). The cited-number override is not applied to it; the count and anchor-offset checks still judge it.
Left alone (tallied r344): titles held a week AFTER the page or far off (held neighbour misfiled, not this page), 3-digit Concise
Crossword numbers 1993-99 (own series, correct refusal), and truncated digit reads (1, 2, 11, 28) of 1970-74/1983-84."""
import datetime
import re
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale weekly page refused for a title filed a week back, the solution heading read for the title, the next number of the filed run since"
REREAD = "2026-12-01T15:38:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
WEEKLY = ("galesundaytimes", "galesundaytelegraph", "galeindysunday")
TAKEN = re.compile(r"already filed for (\d{4}-\d\d-\d\d), not (\d{4}-\d\d-\d\d)")


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.paper_of(Path(rel)).key not in WEEKLY or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        m = TAKEN.search(str(v.get("refused") or ""))
        if m and datetime.date.fromisoformat(m.group(1)) == datetime.date.fromisoformat(m.group(2)) - datetime.timedelta(days=7):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
