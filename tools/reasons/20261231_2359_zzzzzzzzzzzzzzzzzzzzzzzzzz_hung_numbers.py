"""HUNG_NUMBERS / TITLE_QUARTERS_SHALLOW (fa.hung_margin, fa.title_quarters, fa.quarter_rising; read-time, no scan, solution
or key reads them).
Fault (12-23, Gale Telegraph 1930-31, title over the grid, four clue columns under it): the crop began 15 px left of the grid,
between column 1's hung numbers and its words (72 pages, 526 blank lights); the column order then failed on the numbers lost; and
ink under the lists (notices) kept pages from being read in four columns at all.
Fix (no paper or year named): the lights the chosen window leaves blank are filled from one more read of the four columns by
the scan readers (hung_fill): left edge measured from the ink, no column dropped as prose, one misread number passed over, a
DOWN heading over the third column. The windows a page is judged by are read as before, so no clue they file is lost.
Due: a 1930-31 Gale Telegraph page left unfiled from a title-over window with MOST or fewer blank lights, read before REREAD."""
from fix_reasons import Reason

TEXT = "Page with four clue columns under its grid lost the first column's hung numbers, read from the measured edge since"
REREAD = "2026-12-24T10:01:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
#: The most blank lights a page may have to be read again for them: on ten unfiled pages read again the fill laid 68 lights and
#: completed no page, so a page far from whole waits for its next read.
MOST = 3
EDITIONS = ("GaleTelegraph1930UKEnglish/", "GaleTelegraph1931UKEnglish/")


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not str(row.get("edition") or "").startswith(EDITIONS) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("window") in fa.TITLE_OVER_KINDS and v.get("unfiled") and 0 < len(v.get("blank") or {}) <= MOST
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
