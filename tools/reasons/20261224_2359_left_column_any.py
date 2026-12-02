"""LEFT_COLUMN_ANY (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): r359 GaleTimes "refused: no reading
parses" 11 -> 21 (1960-64 x3, 1986 x2, 1987, 2006 x2, 2010, 1954). Their cached default window (x 1200-1750, 500x360) holds only
adverts ("FARMS AND SMALLHOLDINGS"); the ACROSS list stands in ONE column left of the grid, its numbers hanging in the margin, DOWN
running on under the grid's foot ("gridBox: touching its title", every reader "no ACROSS and DOWN lists under the grid"). The one-
column window (left_column: ACROSS/DOWN heading alone on a line left of the grid, read from a RapidOCR strip) was read only for
1980-89 Gale pages; the 1960s pages' headleft probe holds ACROSS only (DOWN is under the cut) so INDY_HEAD_LEFT did not offer it.
Verdict on the 54 + 21 rows: not a regression (44 of 47 newly counted blank rows read identically before; 3 read worse, 2004-10-23,
1943-12-24, 2010-09-25: a VLM-only or times+ch reading replaced the earlier fuller one, not tied to a landing here).
Rule (every Gale paper whose page measures it, no year gate): after a poor default read, a page with no column found whose strip
left of the grid shows an ACROSS or DOWN heading alone on its line is read through that one column ("leftcol" alt), kept only if
_read_best scores it better.
Due: a Gale Times row read before the cutoff, refused "no reading parses", no specific fix."""
from fix_reasons import Reason

TEXT = "Gale Times page refused with no reading parsing whose clue column stood left of the grid, read from that column since"
REREAD = "2026-12-02T12:37:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    return any(v.get("refused") == "no reading parses" for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
