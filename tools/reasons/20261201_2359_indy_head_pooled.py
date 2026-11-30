"""INDY_HEAD_POOLED (fa.indy_two_line, read by fa.indy_titled): a Gale Independent page still untitled after INDY_TWO_LINE, whose heading
"THE INDEPENDENT Crossword" over "No. 2347 ... by Spurius" the two-line rule found for only one reader, so its two-reader vote failed.
r334: "no verdict/no puzzle found" GaleIndependent 28 -> 54 rows (1994 30 of them). Regression check: no. INDY_TWO_LINE (11-28) rescanned
the 1993-12..1994-12 pages: those it titled filed, these were read by it and refused the same way (their ledger rows carry indyTwoLine
with no puzzle), the row count rising as the newly fetched 1994 pages were read.
Shapes (offline over the cached strip reads of the 54): the banner misspelt past the exact pattern ("CROSSWDRD", "GROSSWORD", "INDEPENDISNT":
the ch reader), 13 of the 30; the number line "Ne.2281" (N then a misread o); one reader alone holding the whole heading while the other dropped
the number line (en5 only, 12); the banner read by one page reader and the number and setter by the other (04-21).
General rules (no year gate): (1) the banner is an INDEP... stem followed within ten letters by nine letters at most two edits from
CROSSWORD; (2) the number line's "No" may be N plus any letter; (3) a heading whole in ONE reader (banner, a line opening a clean "No." and
number within the paper's slack, the setter's "by", the geometry unchanged) stands alone; (4) when no reader gives one, the whole-page reads'
lines are pooled (they share the page's coordinates) and a whole heading in the pool stands. Read after scan() (scan_anywhere), so no scan key
moves, and only on pages scan() titled none on (a filed page cannot get worse).
Due: a Gale Independent (daily) row read with no verdict, a scan (not failed) under a current key wholeUntitled with no puzzle, not yet stamped
INDY_HEAD_POOLED_LOOKED, read before the push, no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale Independent page whose two-line heading was found for one reader only (banner misspelt, number line dropped by the other), read whole or pooled since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    rel = str((row or {}).get("edition") or "")
    if not (fa.GALE_INDEPENDENT.item.match(rel.split("/")[0]) and "inputs" in row and not row.get("verdicts")
            and not scan.get("failed") and scan.get(fa.WHOLE_UNTITLED) and not scan.get("puzzles")
            and not scan.get(fa.INDY_HEAD_POOLED_LOOKED)):
        return False
    return row.get("scanKey") in fa.current_keys(fa.GALE_INDEPENDENT) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
