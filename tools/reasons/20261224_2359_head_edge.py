"""HEAD_EDGE (fa.heading_sides, read-time, no scan key moves; r359 cluster "GaleTelegraph | refused: no reading parses", 10 rows, 3 of them
the Saturday prize shape: 2000-12-23, 2000-12-16, 2000-12-09).
Shape tally of the cluster (ledger rows + cached reader lines, no page read): 3 prize pages whose ACROSS/DOWN heading row HEADROW
found and whose every reader still said "no ACROSS and DOWN lists under the grid"; 6 weekday 1999-2000 pages (2000-12-21, 2000-11-09,
2000-10-27, 1999-12-01, 1999-05-12, 1999-02-26: "no clue words" / "N of M counted clues lie on the grid", a different layout, not touched);
1 (2000-12-02) title box at y 5899 near the page's foot, no reason recorded.
Cause (2000-12-23 cached heading strip + page lines): ACROSS column lines run x 239-686 and the grid's left edge is ~725 (its cell numbers
10, 13, 16, 20 stand at x 727-733). heading_sides sought the middle-column grid from ACROSS-heading x + HEAD_GAP (250 px): x 493, inside the
column's own text, so the clipped lines joined the grid's ink and the grid was refused (its left touched the window's edge, `union[0] <= lo+5`).
HEAD_GAP was measured on a page (2000-09-09) whose columns are narrower. 2000-12-09 is the same (lines 208-576, grid from ~645).
Rule (general, any clues-above paper whose page measures a headed pair of columns far apart): the window for the middle column opens at the
ACROSS column's measured right edge (the right end of the lines opening within HEAD_PAD of the heading's left, read under the heading) plus
HEAD_EDGE px when that lies right of the fixed HEAD_GAP, provided a grid-wide window is left. A page whose column is narrower is untouched.
Reads through heading_sides as HEADROW's alternate window (tried after a poor default read, kept only if it scores better) and as the
Saturday default.
Not mended: 2000-12-16's heading strip holds no "Down" word (the DOWN heading read as clutter), so heading_sides finds no DOWN; a
first-clue-line fallback is left for a later round.
Due: a row read before the cutoff, refused "no reading parses" with every unparsed reason "no ACROSS and DOWN lists under the grid", no
older specific reason; a refused row cannot read worse."""
from fix_reasons import Reason

TEXT = "page refused no reading parses whose headed ACROSS column is wider than the gap assumed, the grid between the columns found from the column's own edge since"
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
