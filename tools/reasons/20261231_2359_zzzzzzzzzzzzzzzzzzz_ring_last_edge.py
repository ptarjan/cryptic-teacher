"""RING_LAST_EDGE (fa.past_last_edge / fa.columns / fa.read_puzzle; read-time, no scan, solution or key reads it).
Fault (12-22, Gale Telegraph 1940-05-29 No. 4558): a ringed window's inner edges are the page's ink gutters, its last edge only where the last
column's words were counted to end, and a justified line ending a px or two past it was dropped whole (column to x 3117, "19This joint" to 3118,
"23He is in our" to 3119), so 19 and 23 down stood blank.
Rule: a page left not whole whose ringed read dropped such a line is read again keeping the lines that end past the last edge by no more than a line,
that read kept only when it is whole.
Due: a written ringed read left unfiled with 1-3 lights blank (the slack gives back single lines), read before REREAD."""
from fix_reasons import Reason

TEXT = "Page left blank on a clue whose line ran a pixel past the last column's edge over the grid, read with that line since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
RINGED = "its clue columns over and right of it"  # the verdict's gridBox of a ringed read


def due(row):
    import file_archive_org_puzzles as fa
    return "inputs" in (row or {}) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
        and any(v.get("gridBox") == RINGED and v.get("wrote") and not v.get("complete") and not v.get("lastEdge")
                and 1 <= len(v.get("blank") or {}) <= 3 for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
