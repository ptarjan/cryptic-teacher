"""TELE_NO_ACROSS (fa.tele_across_titled, fa.tele_numbered_hit; r364 cluster "GaleTelegraph | refused: no reading parses", 1965-69, 17 rows
1968-02-08 .. 1968-10-03; and untitled Fridays 1968-08-02, 1968-04-26).
Cause: the page sets the cryptic's clue lists over its grid, headed "No. 13,273 ACROSS" (DOWN a column right), with the Quick's caption and
lists under them. The Quick's lone ACROSS word is the one the title readers anchor on (the cryptic's ACROSS shares its line with the
column's text and the number), so (a) a page with no other number reads "wholeUntitled" (08-02: both readers print "No. 13,273 ACROSS",
no title reader takes it: TELE_HEAD_TITLE wants a number alone, ending its line), and (b) a page titled from the day before's solution
heading has its title box on the Quick's ACROSS (y 4100-4250 of 4300, x ~3100), the lists read from there are the Quick's: "no reading parses".
Rule (general, any clues-above Gale paper, any year): (a) tele_across_titled: a heading row holding "No. N" with ACROSS right after it, N
the number the filed neighbours imply (tele_near_number) where they imply one, else within the paper's slack of the date's, the readers
agreeing on the one number, titles the puzzle (6 clue counts, or 1 where the neighbours imply N), box the ACROSS word. (b) read-time window
"numbered": a title box that lies under the cryptic's own lists (a Quick caption, a "No. N ACROSS" row of its own number, or 6+ clue counts
over it in its column band: tele_title_under_quick) takes, as one more window after a poor default read, the heading found by reading a band
from 700 px left of the box to the page's edge, 1800 px up to it (tele_numbered_hit), N the puzzle's number: the lists run from that heading
to the grid under them. Kept only if crop_window.score reads better, so a filed page cannot read worse.
Measured offline on cached lines (no OCR): 1968-08-02 titles 13273 (box of its ACROSS, 3267,2964); 1968-04-26 does not (page text holds 1
clue count: no cryptic lists read); 1968-04-15/22/29, 05-27 print no cryptic heading in the cached reads (04-29 no crossword text): left.
Of the 17 refused rows 16 have a title box under a full clue list (tele_title_under_quick), 1968-05-14 not.
Due: a Gale Telegraph row read before the cutoff, no older specific reason, (a) tele_across_stale, or (b) a verdict refused or with a blank
light and not complete whose title box lies under the cryptic's lists (tele_across_hit_due)."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose cryptic is headed No. N ACROSS over its lists, the numbered heading titling it or opening its clue window since"
REREAD = "2026-12-03T13:52:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    if not fa.tele_across_stale(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    if fa.specific_fix_reason(row):
        return False
    if rescan(row):
        return True
    return bool(row) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and fa.tele_across_hit_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
