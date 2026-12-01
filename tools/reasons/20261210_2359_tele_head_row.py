"""HEADROW (fa._read_window alternate window "headrow", fa.heading_pair_row, heading_sides for any clues-above paper; read-time, no scan
key moves): r344 cluster "GaleTelegraph | refused: no reading parses", 30 rows, mostly 1999-2004 Saturday prize pages (2000-12-23, 2000-12-21).
Shape (cached page read of 2000-12-23, ledger verdicts "no ACROSS and DOWN lists under the grid" from all four readers): the cryptic's
ACROSS (x 232) and DOWN (x 1731) headings stand on ONE row (y 3979), 1,400 px apart, the clue columns under them with the grid and the
prize rules in the middle column between; the scan's title box is a full-width line or a clue line under that row (y 4384) and the grid
grid_under_clues located is the SOLUTION's near the page's foot (y 5930, under "Solution No.23,309" at y 5312). telegraph_over_title pairs
only headings 330-430 px apart and heading_sides asks the headings to stand UNDER the title box, so neither found the pair.
Rule (general, any clues-above paper, weekday or year never gates it): when the page's cached read holds exactly one ACROSS/DOWN pair on
one row at least HEAD_DOWN px apart, that row is the title for heading_sides, whose middle-column grid and two columns are then read. It is
an alternate window, tried only after the default read is poor and kept only if it scores better, so no page that reads is moved.
Due: a row read before the cutoff, refused "no reading parses" with every unparsed reason "no ACROSS and DOWN lists under the grid"
(no specific reason); a refused row cannot read worse."""
from fix_reasons import Reason

TEXT = "page refused no reading parses with its ACROSS and DOWN headings on one far-apart row, the grid between those columns read since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        if v.get("refused") != "no reading parses" or v.get("complete"):
            continue
        why = {str(w) for w in (v.get("unparsed") or {}).values()}
        if why and why <= {"no ACROSS and DOWN lists under the grid"}:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
