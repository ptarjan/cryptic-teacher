"""UNDER_THREE (fa.under_three; Gale Independent on Sunday Beelzebub 2013-15 pages with three clue columns under the grid).
Cause (r364, traced on the cached RapidOCR/Tesseract words of Beelzebub 1223, 1231, 1299): the three print columns of clues stand inside
the grid's width (numbers at x 999, 1254, 1509 under a grid 1001-1721, pitch 255), no third column overhangs it, so the default read cut
TWO windows and the first held print columns one and two. columns() reads a window's words by row: a line of column two standing level with
a line of column one was read as part of it ("some (6) losing good areas of skin", "22 Chapter lacking interest including British"),
and the readers, all cut alike, agreed. With the three windows cut at the columns' numbers the same words give each clue as printed:
24 of the 24 clues a hand correction (96696d524c3) put right on 1223, 1231 and 1299 are in the new reading, 0 of 24 in the old
reading; the joined rows of the 13 pages below go from 9-12 to 0-1. Scan keys do not move.
Rule (any paper, default read, measured on the words): three evenly pitched print columns of clue-number starts under the grid, the old
gutter between the second and third: windows cut just left of the second and third columns' numbers.
Due: the 13 Beelzebub pages whose filed clues, on the cached words, hold a clue the new reading lacks (7-11 clues on 10 of them; 1210
5; 926 and 1010 one each, not listed). The held clues go through keep_held_clues: neighbour_words_dropped / glue_mended take the
reread's clue for 25 of the 30 hand-corrected clues (881 included); a clue that merely lost a stray "Down" heading stays held."""
from fix_reasons import Reason

TEXT = "Independent on Sunday Beelzebub page with three clue columns under its grid, read in two windows that ran columns together, cut at the columns' numbers since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the push minute (UTC)
PAGES = frozenset("GaleIndependentSunday" + d[:4] + "UKEnglish/" + d for d in (
    "2013-05-12", "2013-05-19", "2013-06-16", "2013-07-14", "2013-08-11", "2013-09-08", "2013-09-29",
    "2013-10-06", "2013-11-03", "2013-12-01", "2014-02-09", "2015-01-25", "2015-04-19"))


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    return rel in PAGES and not fa.specific_fix_reason(row) \
        and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
