"""COLUMN_TOP (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): r363 GaleTimes "no reading laid a clue on it"
86 rows (1940-44 23, 1945-49 19, 1960-64 12, 1935-39 8). Cached reader lines of the 36 blank lights whose number is in no reader
line at all: most are a clue set at the TOP of a print column whose number and first line(s) sit above the window's top edge (1944-06-10
24-across: the column before it ends on 23's count and the "SOLUTION OF PUZZLE" line, the next column's first read line is a stray
fragment ("egg that") then "...posited in the nest? (6)" over 25's number; 1944-06-23 2-down likewise with its first line cut). LOST_LINE,
LOST_EDGE, HEADLESS_HEAD and COLUMN_BREAK all need the missing clue's neighbours in ONE column, or its head at the foot of the one
before; none looks above a column's first read line.
Rule (general, read-time, any paper whose page has its column lines, fa.lost_line_top): when the clue before a blank light ends a
column on a count and the clue after it is the first numbered clue of the next column, the band runs from LOST_EDGE_LINES line heights
above that column's first line down to the clue after it, the column's width, read from the page's own pixels; the same checks apply
(agreement of two Tesseract variants, number-led text, a count that fills the light, held words), so a light left blank stays as it
was and no page reads worse.
Due: a Gale row read before the cutoff, unfiled, not refused, 1-3 blank lights all "no reading laid a clue on it", none of them the
list's first light (HEADLESS_HEAD's), no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with a light no reading laid a clue on, its clue's head above its print column's first read line, the band over the column read again, for every Gale paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MOST = 3


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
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
    return 0 < len(blank) <= MOST and all("no reading laid a clue" in str(w) for w in blank.values()) \
        and not any(str(lid).split("-")[0] == "1" for lid in blank)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
