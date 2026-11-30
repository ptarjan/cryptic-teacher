"""TELE_NEAR_TITLE (fa.tele_head_titled, tele_near_number): a Gale Telegraph page read whole with no title found ("puzzles: [],
wholeUntitled", no verdict), r334 cluster "no verdict/no puzzle found": 130 rows (112 in r333).
Regression check: not one. The +18 are 1969-01..03 rows read 11-30 for the first time (TELE_HEAD_EARLIER's year); 31 of the 1969
rows hold a TV-listings page (no crossword word). TELE_HEAD_FIRST / LATTICE_HOLD touch rows with a title; these have none.
Shape tally by the cached whole-page reads (GaleTelegraph<year>UKEnglish_<date>_0_page.{ch,en5}.json), 130 rows:
  66 no clue list at all (fewer than 4 clue counts; 31 are 1969 TV pages): the fetched Gale doc holds no crossword, a wrong page.
  14 + 3 a PRIZE FINANCIAL CROSSWORD (the Saturday City page, 1971-07..1972-06; 1971-04-24, 1971-10-16, 1972-05-27 print it under
     "How much do you know about the City?" with no caption): 28-34 clue counts, a lone ACROSS, no cryptic. A wrong page too, and
     the reason the parked neighbour-implied titling (refs/parked/tele-dated-1129) "titled 22/51": it numbered the Financial
     crossword as the day's cryptic. Nothing here may title a page by its date alone.
  ~45 a cryptic's clue lists (4-30 counts, a lone ACROSS, a Quick under its caption), no number read as the title.
Cause of the last group's biggest readable part: tele_head_titled kept a heading figure only within GALE_TELEGRAPH.slack of
telegraph_expected_number, which runs six a week from two anchors (1985, 2009) and lies 40-70 under the paper's numbers in
1970-75 (1970-01-07: 13,646 expected; the page's "SOLUTION No. 13,715" gives 13,716 and the filed neighbours imply 13,716). Eight
pages in 1969-82 read the right number in both readers (1969-05-08, 1970-01-07/14/30, 1970-03-12, 1975-11-15, 1982-07-30) and
were thrown out as far from the anchor; the same pages count only 3-5 clue words, under TELE_SOL_CLUES (6).
Rule (outside scan(), scan keys unchanged): a heading figure also stands when it is exactly the number the filed neighbours imply
for the date (tele_near_number: the neighbours either side run unbroken, one a issue, no other date holds it), and a page whose
vote is that number needs only one clue count (TELE_NEAR_CLUES): the number agreeing with the neighbours, read twice, is the proof
it is the cryptic's page. Only widens what tele_head_titled took; pages titled before keep their title. Stamped TELE_NEAR_LOOKED.
Due: a Gale Telegraph row read with no verdict whose scan (not failed, no puzzle) lies under a current key, looked over by
tele_head_titled without TELE_NEAR_LOOKED, and which tele_head_titled would now title: scanned again, then read, before the cutoff."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page with no title found, a heading figure the filed neighbours' number confirms titling it since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    if not fa.tele_near_stale(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
