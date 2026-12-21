"""TELE_PUZZLE_TITLE (fa.tele_head_titled): a Gale Telegraph page read whole with no title found ("puzzles: [], wholeUntitled", no
verdict) whose cached whole-page reads (both readers) hold the daily's own title line, "To-day's Puzzle No. 4,073" or "Daily
Telegraph and Morning Post Crossword Puzzle No. 4,292", and the day before's heading "Solution OF PUZZLE No. 4,072". 12-21 first-read
census, 88 1930s pages "nothing filed": ~40 Children's Crossword pages and ~25 with no crossword (correct nothing), 11 of these.
Cause: TELE_HEAD_TITLE took a bare number or "crossword No N", TELE_HEAD_SOLUTION "Solution No N" only, so neither form matched;
the 1930s print carries no clue counts (TELE_SOL_CLUES 6 not met) and a Quick caption over the cryptic put its ACROSS "under the
Quick's", so the lone ACROSS the vote needs was none. The page's own Gale citation is the prize competition's number (N-5), unusable.
Rule (outside scan(), scan keys unchanged; no paper or year named: any page the Gale Telegraph chain reaches): TELE_PUZZLE_TITLE, a line
ending "puzzle No. <figures>" with no solution/prize/competition/quick word, titles with the number its figures give; TELE_HEAD_SOLUTION
also reads "Solution OF PUZZLE No. N" (+1). A reader that read the title line AND the solution heading giving one number (a news page prints
neither) stands for the clue counts and the ACROSS; with the title line read alone, the counts stay required and an ACROSS under the Quick
caption counts. The title line is the box (the clues-above reader finds the grid under or over it: title_heads_grid). Every number
still passes the slack of the date's number and the filing's own number checks. Stamped TELE_PUZZLE_LOOKED.
Due: a Gale Telegraph row read with no verdict, scan untitled under a current key, looked over by tele_head_titled without
TELE_PUZZLE_LOOKED, which tele_head_titled would now title: scanned again, then read, before the cutoff."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page with no title found, its \"Puzzle No. N\" title line and \"Solution of Puzzle No. N\" heading read since"
REREAD = "2026-12-21T13:30:00+00:00"


def rescan(row):
    import file_archive_org_puzzles as fa
    if not fa.tele_puzzle_stale(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
