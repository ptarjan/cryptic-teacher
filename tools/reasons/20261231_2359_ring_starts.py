"""RING_STARTS (fa.ringed_columns: ring_heading, ring_start_columns, the lifted window top; read-time, no scan key moves). Follows
20261204_2359_ringed_columns: its pages read after that fix (Gale Telegraph 1941-43: 1941-03-11, -12, -14, 1943-06-07, -08, -10, -11) still ended
"no ACROSS and DOWN lists under the grid". Causes measured on their cached probe words: (a) the ACROSS heading read glued to the puzzle number
("No.4.801 ACR0SS", "3ACROSS") so the anchored heading test failed; (b) the ch reader merges lines across the gutters, so word coverage never
dropped to one and no column was found; (c) the window top began under the heading row (1943-06-07: scan title box 35 px under it).
Rule (any clues-above paper, decided by the page's words): the heading may carry a number before it; with no gutters, the columns are the clusters
of the left edges of number-led words (justified columns start every clue at one x); a window whose words hold no ACROSS heading is lifted a line
at a time (at most RING_LIFT_ROWS). Kept only if crop_window.score reads better, as the ringed window is.
Due: a clues-above row read before the cutoff, refused "no reading parses" with every reader's text "no ACROSS and DOWN lists"."""
from fix_reasons import Reason

TEXT = "clues-above page whose ringed columns were not found (heading glued to the number, gutters hidden by merged lines, top under the heading), read since from the columns' left edges"
REREAD = "2026-12-04T14:16:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row) or not fa.paper_of(row.get("edition", "")).clues_above:
        return False
    for v in row.get("verdicts") or ():
        texts = list(v.get("unparsed").values()) if isinstance(v.get("unparsed"), dict) else []
        if v.get("cause") == "no-reading-parses" and texts and all("no ACROSS and DOWN lists" in str(t) for t in texts):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
