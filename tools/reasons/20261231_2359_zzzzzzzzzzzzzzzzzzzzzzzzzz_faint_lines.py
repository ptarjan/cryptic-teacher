"""FAINT_LINES (fa.faint_windows, in blank_relaid; read-time, no scan, solution or key reads it).
Fault (12-24): RapidOCR's detector drops a line box whose mean score is under box_thresh, and a justified line with wide gaps between its
words averages under it though the print is clear ("31 It's  made  from  the  ends", telegraph-7583). Neither reader held the line, so
no vote or relay could lay the clue and the page stayed unfiled over it.
Rule (no paper or year named): a page BLANK_RELAY leaves a light blank on has its cached clue windows read again at the detector's pixel
threshold, and BLANK_RELAY's own gates lay what those lines print.
Due: a row read before REREAD, no older specific reason, with a verdict not refused or skipped for another cause, its number unfiled,
at most MOST lights blank: a page missing more is rarely made whole by the lines a threshold dropped."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page left with a clue blank whose wide-spaced line the text detector dropped, its clue windows read again keeping every line"
REREAD = "2026-12-24T13:20:00+00:00"
MOST = 1  # replay: 5 pages missing one clue were made whole, none of 3 missing two


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    series = fa.filing_series(fa.paper_of(Path(rel)))
    return any(not v.get("refused") and str(v.get("skip") or "a clue is blank").startswith("a clue is blank")
               and v.get("number") is not None and 0 < len(v.get("blank") or ()) <= MOST
               and fa.filed_state(series, v["number"]) is None for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
