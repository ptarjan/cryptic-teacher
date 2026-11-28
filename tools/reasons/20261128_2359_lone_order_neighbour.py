"""LONE_ORDER_NEIGHBOUR (Held.steady): a Gale Telegraph / Independent / FT page refused "No N on DATE is out of date order
with No A on D1 and No B on D2" where one of the two neighbours is a lone filed number, off its date's count by more than the
run it sits in can explain (r320: Telegraph 1984-09, 18237 filed 1984-09-26 for the page's 18257, stranded 04..25 September;
1983-06-10's 17834, really 17848, stranded 05-19..06-09; Independent 1995-03-06's 2608 and 1996-04-20's 2960 the same).
Cause: Held.steady dropped a spike only when it was more than 20 off BOTH flank medians (r259), a constant: the Telegraph's
offsets hold within +-3 a month, so a number 14-17 off its neighbours' stayed "steady" and each such number was the only filed
neighbour a month of unfiled titles was placed against.
Rule (measured, no year or paper gate): the filed number is dropped as a lone spike when it is off both flank medians (the
4 filed either side, two or more each) by more than twice the range those flanks' own offsets cover, plus 2; a step puts it
on one flank's side, and scatter within the range is the paper's own.
Due: a refusal naming a neighbour no longer filed for that day or no longer steady, read before the cutoff. The misfiled files are
not renamed here."""
from fix_reasons import Reason

TEXT = "page refused out of date order with a lone misfiled neighbour, placed among the steady neighbours since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import re
    import datetime
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not re.match(r"Gale(Telegraph|Independent|FT)(19|20)\d\dUKEnglish/", rel) or "inputs" not in row:
        return False
    refused = [str(v.get("refused")) for v in row.get("verdicts") or ()
               if v.get("cause") == "number-date-mismatch" and "out of date order" in str(v.get("refused"))]
    if not refused or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    try:
        paper = fa.paper_of(fa.CACHE / rel)
        held = fa.held_dates(fa.filing_series(paper))
        steady = fa.Held.of(held).steady(paper.expected)
    except (OSError, ValueError, KeyError, TypeError):
        return False
    for why in refused:
        for n, day in re.findall(r"No (\d+) on (\d{4}-\d\d-\d\d)", why.split(" is out of date order with ", 1)[-1]):
            # a neighbour since renamed away (3626 on 1999-03-22) is as stale as one no longer steady
            if steady.get(int(n)) != datetime.date.fromisoformat(day):
                return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
