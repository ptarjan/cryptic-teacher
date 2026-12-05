"""INDY_STACKED (fa.indy_stacked_banners and the 1-4 figure number of fa.indy_two_line, read by fa.indy_titled): a Gale Independent page
whose heading prints "THE INDEPENDENT" and "CROSSWORD" on two stacked lines over "No. 130 ... by Marcy". The paper numbered 1-999 in its
first three years (1986-89); the two-line rule took four figures only and a banner in one line only, so no title was found.
Measured offline over the cached strip reads (CROPS titles) of 27 editions 1987-03, 1987-12, 1988-01, 1988-10: both readers (ch, en5) give the
printed number, consecutive across days, on 25 (125-137, 379-385, 630-634); the two with none are Saturdays 1988-10-15 and 10-22.
General rule (no year gate): the number's figures may be any count to four, the paper's slack round the date's number keeping strays out; a
banner may be INDEP... over a line of CROSSWORD (two edits) starting within the first line's height and under it. Read after scan()
(scan_anywhere), so no scan key moves; only pages scan() titled none on.
Due: a Gale Independent (daily) row read with no verdict, a scan (not failed) under a current key wholeUntitled with no puzzle, not yet
stamped INDY_STACKED_LOOKED, read before the push (or scanned, never read), no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale Independent page whose heading stood on stacked lines with a one to three figure number (THE INDEPENDENT over CROSSWORD over No. 130 by Setter), read since"
REREAD = "2026-12-05T01:01:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    rel = str((row or {}).get("edition") or "")
    if not (fa.GALE_INDEPENDENT.item.match(rel.split("/")[0]) and not row.get("verdicts")
            and not scan.get("failed") and scan.get(fa.WHOLE_UNTITLED) and not scan.get("puzzles")
            and not scan.get(fa.INDY_STACKED_LOOKED)):
        return False
    return row.get("scanKey") in fa.current_keys(fa.GALE_INDEPENDENT) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
