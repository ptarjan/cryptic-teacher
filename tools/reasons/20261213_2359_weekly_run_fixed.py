"""WEEKLY_RUN_FIXED (fa.filed_number / fa.weekly_prior_week_number, read-time after scan(): no scan key moves, solution_key unchanged).
r346 Gale Sunday Times refusals: "No N is not near the N the date implies" (30, left refused; 1993-99 3-digit titles that are the Concise's own weekly
series, 1972-84 truncated or garbled digits "2", "11", "28", "16064", "9047"), "No N breaks the weekly run" (19, 1969-78: the title
exactly one under the number the unbroken filed run gives, 63 of 80 tallied; the page prints last week's "Solution No N-1" heading and
the week before is not filed itself, so the filed-a-week-back test saw nothing) and "No N is out of date order" (15, 1994: 20 pages
refused against the stray sundaytimes-3533 filed for 1994-06-19, the page's 3553, which stays on disk beside sundaytimes-3553).
Not taken: the 1993-99 "not near" titles are the Concise box (its own series, correctly refused).
Rule (general, every weekly Gale paper: Sunday Times, Sunday Telegraph, Independent on Sunday): where the filed puzzles either side of a
page run unbroken (both whole weeks off, as many numbers as weeks: fa.sunday_implied) the date has one number. A title one under that number, held for no other day, is
last week's heading read for the title: the page is n + 1. The count and anchor-offset checks still judge the number; with no unbroken
run the rule does nothing, so a lone misfiled neighbour breaks the run (and the page stays refused) rather than being trusted.
Due: a Gale weekly paper's row read before the cutoff refused "breaks the weekly run" or "out of date
order", no specific fix due (the stale-neighbour rows, whose neighbours were refiled since, are read again with them)."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale weekly page refused for a title one under its unbroken filed run, last week's heading, the next number since"
REREAD = "2026-12-01T19:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
WEEKLY = ("galesundaytimes", "galesundaytelegraph", "galeindysunday")
SHAPES = (" breaks the weekly run ", " is out of date order with ")


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.paper_of(Path(rel)).key not in WEEKLY or fa.specific_fix_reason(row):
        return False
    return any(v.get("cause") == "number-date-mismatch" and any(s in str(v.get("refused")) for s in SHAPES)
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
