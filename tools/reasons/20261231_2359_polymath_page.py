"""OTHER_SERIES_TITLE (fa.other_series_titles / other_headed / other_series_grid, cited_box, cited_headings' CITED_TITLE_BARE): sixteen
FT Saturday files were the Polymath (17x17 general knowledge, "POLYMATH 493 SET BY FALCON") filed as ftcryptic under the cryptic's
number: ftcryptic-11803 13031 13048 13054 13060 13072 13078 13084 13090 13102 13120 13138 13150 13339 13380 13506 (the files are
removed in the same push).
Cause: a Gale FT Saturday page prints two crosswords side by side, the Polymath left (its title over its own ruled block, 720 px) and the
cryptic right ("CROSSWORD 13,O31 SET BY MUDD", its block 674 px). The page's citation is the bare word "Crossword", so the number comes
from the neighbouring issues (cited_settled "pinned"/"bracketed") and cited_box looked for the title box: the heading "CROSSWORD 13,O31"
has no "No" before its figures, so CITED_TITLE_NUMBER read none and no heading agreed with the number; the fallback took the first ruled
block with an ACROSS heading beside it, the Polymath's. Its grid and clues were read and filed under the cryptic's number (readAt 12-08:
15 pages, the 16th, 11803, held its file already and read "already held: the reading votes in cross_validate.py").
Rule (read-time and in cited_titled, outside scan(): no scan or solution key moves): (1) a title line "CROSSWORD <figures> SET BY" is a
number's title (CITED_TITLE_BARE; figures' look-alikes O l I S read as 0 1 1 5), so the cryptic's own title box agrees and is taken first;
(2) a lattice block that another series' title heads (the line naming the series with its number and "set by": OTHER_SERIES_TITLE,
the nearest block that title stands in a title band of) is never the cited puzzle's; (3) a grid read on such a block is refused "not-a-grid"
(other_series_grid) whatever title led to it. No year gate, no size constant: the series' sizes on master are 15x15 in 14,867 files and
17x17 in these 16 alone.
Due: the sixteen editions read before REREAD; their scans titled by the citation and not yet stamped CITED_SERIES are scanned again
first (the old box stood on the Polymath's block). Cryptic page held for all sixteen (the page holds both crosswords, leaf 0)."""
from fix_reasons import Reason

TEXT = "Gale FT Saturday page whose puzzle was the Polymath filed under the cryptic's number, the cryptic's own title and block read since"
REREAD = "2026-12-09T18:40:00+00:00"  # hand-stamped past the push: the lander only stamps a 23:59 placeholder
EDITIONS = frozenset({
    "GaleFT2005UKEnglish/2005-04-02", "GaleFT2009UKEnglish/2009-03-21", "GaleFT2009UKEnglish/2009-04-11",
    "GaleFT2009UKEnglish/2009-04-18", "GaleFT2009UKEnglish/2009-04-25", "GaleFT2009UKEnglish/2009-05-09",
    "GaleFT2009UKEnglish/2009-05-16", "GaleFT2009UKEnglish/2009-05-23", "GaleFT2009UKEnglish/2009-05-30",
    "GaleFT2009UKEnglish/2009-06-13", "GaleFT2009UKEnglish/2009-07-04", "GaleFT2009UKEnglish/2009-07-25",
    "GaleFT2009UKEnglish/2009-08-08", "GaleFT2010UKEnglish/2010-03-20", "GaleFT2010UKEnglish/2010-05-08",
    "GaleFT2010UKEnglish/2010-10-02"})


def _before(row):
    import file_archive_org_puzzles as fa
    return bool(row) and "inputs" in row and row.get("edition") in EDITIONS \
        and bool(fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not _before(row) or scan.get("failed") or scan.get(fa.CITED_SERIES):
        return False
    if not any("cited" in (p.get("titleReadBy") or ()) for p in scan.get("puzzles") or ()):
        return False
    return row.get("scanKey") in fa.current_keys(fa.GALE_FT)


def due(row):
    return _before(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due, rescan=rescan)
