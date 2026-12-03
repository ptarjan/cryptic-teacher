"""TELE_PRIZE_LINE (fa.tele_prize_line_titled, outside scan(): no scan key moves; r363 cluster "GaleTelegraph | no verdict/no puzzle
found" 11 -> 21 rows, all 1968-02..1968-10, read once each 12-02 21:03 .. 12-03 10:48 and never read before: not a regression of
TELE_HEAD_GRID_BAND (landed 11:07, blank-lights only; their ledger rows are one scan row then one read row, no earlier read).
Cause: a 1968 Monday's page prints no heading over its cryptic (no "No. N ACROSS", no "SOLUTION No. N"): the page's one ACROSS/DOWN pair
is the Quick's, and the only number is the Saturday prize's competition line, "SOLUTION COMPETITION / OF OCT. 5-NO. 13,328" in the
solution column. tele_sol_titled / tele_head_titled / tele_loose_titled want a "Solution No. N" heading or a lone heading number, so none
titled it ("puzzles: [], wholeUntitled"). Shape tally of the 21 (cached page reads): 17 Mondays with the competition line (14 hold the
cryptic's clue lists above the Quick caption: fixed here; 3 hold no clue list or too few: 1968-04-22, 1968-05-27, 1968-04-15, the cryptic
on another page: wrong fetch, left), 1968-04-29 no crossword text at all (wrong page), 3 Fridays with the cryptic's own heading read
by the page readers but not titled (1968-08-02, 1968-06-28, 1968-04-26): left.
Rule (general, any Gale Telegraph page, any year): a page printing a "SOLUTION COMPETITION OF <date>-NO. N" line (the Saturday prize
of <date>, a Saturday up to two weeks before the page) is titled N + the issues from that Saturday to the page's date
(issues_between: six a week), when every reading of the line gives the same number, the filed neighbours imply no other number, the page
holds 6+ clue counts and clue_block_heading finds the cryptic's block (its box). The printed date, not the paper's date anchors (40-70
off in 1968), proves the number. Stamped TELE_PRIZE_LINE_LOOKED; tried only where the other title readers found none.
Due: a Gale Telegraph row read whole with no title and no verdict, looked over by tele_sol_titled but not by this reader, which would
title it off the cached reads: scanned again, then read, before the cutoff."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page with no title found, the Saturday prize's competition line and its date titling it since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    if not fa.tele_prize_line_stale(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
