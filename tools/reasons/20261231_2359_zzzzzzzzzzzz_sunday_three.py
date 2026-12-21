"""SUNDAY_THREE (fa.sunday_headings_loose / sunday_across_labels / sunday_no_labels, SUNDAY_FIGURES; outside scan(): no scan key moves).
Fault (12-20, st30b_NOTES.md): 4 of 5 Gale Sunday Times pages of 1933-34 headed "CROSS-WORD PUZZLE No. 452/460/464/472" were filed nothing: the
heading's number IS in both cached whole-page reads ("No.460", "No. 472"), but the loose finders took only four figures ("2,601"), so no
three-figure number of the 1930s could be read, and sunday_read_title found none though the unbroken filed weekly run (sunday_implied)
gives exactly it (452 on 08-27, 460 on 10-22, 464 on 11-19, 472 on 01-14) and Gale's citation names the same.
Rule (no paper or year named): the finders read three figures as well as four; the existing tests judge the number (within the slack of the
date's, or exactly the weekly run's). A three-figure number read by the loose stage alone (no run) stands only where Gale's citation names it too.
Not helped: 1932-07-31 (No 396): the heading is in neither reader's words (only "Solution OF PUZZLE No.395", which tele_loose_heading does not parse).
Cached-words check: the 4 pages title 452/460/464/472 (weeklyRun); 74 filed Sunday Times pages 1940s-2000s (every 5th-ish of 2832 held,
cached reads present): 0 numbers changed.
Due: a Gale Sunday Times row read whole with no title and no verdict, current scan key, that sunday_titled now titles off the cached reads;
scanned again, then read, before the cutoff."""
from fix_reasons import Reason

TEXT = "Gale Sunday Times page whose three-figure heading number the finders could not read, read again with it"
REREAD = "2026-12-21T01:40:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    return fa.sunday_three_stale(row) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
