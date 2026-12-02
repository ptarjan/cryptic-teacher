"""LOST_SIDE (read-time only, in file_archive_org_puzzles.lost_lines; scan keys and solution_key unchanged): LOST_LINE read a light's
lost line in the band between the clue before it and the clue after it, the column's width. Where two printed columns share the
reader's lines (a line run across the gutter: "4 There's one thing 22 Weaver who was translated (6)." the next row of both columns
lost, 1963-05-24 23 down; 1963-02-25 22 down; 1964-02-18 25 down) that band is both columns wide, the text reads left column then
right, the light's number does not open it, and the light stayed "no reading laid a clue on it". r357: 49 Gale Times rows, 1950-64
mostly, one or two lights blank, ch and en5 both with the merged line and no line of its own.
Rule (general, any paper whose page has its columns' lines): a band LOST_LINE's whole-band and column-break reads left blank is
read again in each piece the page's own pixels part at a vertical gutter (a clear run of 0.6 line heights through the whole
band, pieces of 4+ line heights, at most 3, right to left); a text is kept only when it opens on the light's number, closes on a
count that fills the light and passes the same checks as LOST_LINE's, so a piece of another column reads nothing and a light
left blank stays as it was.
Due: a Gale row of a paper in fa.ALT_WINDOW_PAPERS read before the cutoff whose last verdict is not refused, still unfiled, with
1-3 blank lights, every one "no reading laid a clue on it", no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with a light no reading laid a clue on, its line read again in each piece of its band the page's gutters part, for every Gale paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MOST = 3


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.paper_of(Path(rel)).key not in fa.ALT_WINDOW_PAPERS or fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    return 0 < len(blank) <= MOST and all("no reading laid a clue" in str(w) for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
