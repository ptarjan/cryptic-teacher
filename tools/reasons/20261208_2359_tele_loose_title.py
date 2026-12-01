"""TELE_LOOSE_TITLE (fa.tele_loose_titled, outside scan(): no scan key moves): a Gale Telegraph page read whole with no title found
("puzzles: [], wholeUntitled", no verdict). r342 cluster "no verdict/no puzzle found", GaleTelegraph 135 rows (114 in r341), Gale
Sunday Times 88.
New rows (21 in the Telegraph cluster): all 1968-10..1969-05, fetched and first read 11-30; not a regression (TELE_HEAD_EARLIER's
years); they hold no verdict and no TELE_SOL_LOOKED, so tele_sol_stale already scans them again (40 such rows). Most are 1969 TV pages.
Shape tally by the cached whole-page reads (_page.{ch,en5}.json), Telegraph 135:
  ~66 no clue list (under 4 counts, 1969 TV pages, 1971-10-02 / 1973-05-15 and 1975-86 news pages): a wrong fetch, not fixed.
  ~14 + 8 the Saturday PRIZE FINANCIAL CROSSWORD (1971-07..1972-06): never numbered.
  ~28 a cryptic page (clue lists, "Solution NO. n" heading): the biggest fixable group. 21 print a solution heading both readers
     read (1968-10-31, 1969-05-08, 1970-01-07/14/30, 1970-03-12, 1973-03-01, 1974-01-02, 1975-11-15, 1980-09-05, 1982-07-30, ...);
     tele_head_titled drops them for under TELE_SOL_CLUES (6) clue counts (the 1970s pages read 3-5), or no ACROSS alone in its line
     (it is read into the column), or a torn word ("SOLTONNO.18,115", "SOLUTTON No, 16,453").
Sunday Times 88: 64 hold no puzzle (TV pages 1968-69, "Solution to NNNN" beside TV listings: 8), 24 puzzle-like; left.
Rule (general, outside scan()): when EVERY page reader prints exactly one solution heading (a word like "solution" by
SequenceMatcher >= SUNDAY_HEAD_LIKE, "No", a number), all give the same number, the puzzle one more lies within the paper's
slack of its date's number, and the page holds a clue count and a cryptic anchor under no Quick caption (topmost lone ACROSS,
else a lone word like "crossword"), the page is titled by it. The heading only the cryptic's page prints, read the same by every
reader, is the proof the counts and the lone ACROSS were to give. Never titles by date alone. Stamped TELE_LOOSE_LOOKED.
Due: a Gale Telegraph row read with no verdict, scan under a current key, no puzzle, looked over by tele_sol_titled but not by
tele_loose_titled, which would title it off the cached reads: scanned again, then read, before the cutoff."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page with no title found, the solution heading every reader prints titling it since"
REREAD = "2026-12-01T14:35:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    if not fa.tele_loose_stale(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
