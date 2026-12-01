"""LOST_EDGE (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): LOST_LINE's band (the page's pixels between the
last line of the clue before a blank light and the first line of the clue after it) was found only for a light with a clue on each side
in its direction, so a direction's FIRST light (no clue before it) and LAST light (none after it) stayed "no reading laid a clue on it"
however the line was lost. r346 GaleTimes "blanks: no reading laid a clue on it" 27 -> 58: all 82 rows of that and the "no reading parses"
cluster were reread 12-01 (79 same, 3 better, 3 worse of 82 by blank count between the last read before 12-01 and the last after; no
landed fix made them worse in bulk), and of the 1-3 blank rows' lights about 17 stand last and about 15 first in their direction in the
readers' text (the line is the column's bottom line, "(7)." alone, or the line under the ACROSS/DOWN heading).
Rule (general, read-time, any paper whose page has its column lines, fa.lost_line_band): a first light's band opens under the column's own
heading line of its direction and closes at the first clue's top line; a last light's band opens under the last clue's last line (one that
ends on a count) and closes at the next line of that column, else after LOST_EDGE_LINES lines of the clue's height. The same gap
measure (0.8 to 5 line heights), the same agreement of two Tesseract variants, number-led text, a count that fills the light and held
words apply, and a light left blank stays as it was, so no page reads worse.
Due: a Gale row of a paper in fa.ALT_WINDOW_PAPERS read before the cutoff whose last verdict is not refused, still unfiled, with 1-3
blank lights, every one "no reading laid a clue on it", no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with a first or last light no reading laid a clue on, its line read again in the band under its direction's heading or last clue, for every Gale paper"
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
