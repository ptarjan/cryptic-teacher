"""LOST_LINE (read-time only; the clue read in its own band, scan keys and solution_key 432a5818529a9b11 unchanged): a light "no reading
laid a clue on it" whose clue's line the readers lost whole (no column of any reader opens a line on its number: a gap between the clues
either side of it) or kept as a number and a count with no words between ("13 (6,5).", both RapidOCR readers) stayed blank, however
many windows were read: every reader lost the same line. r343 (GaleTimes, 182 rows left of 247; of the 83 with one blank light 37 had
no line for it in either reader's cache, 17 a wordless one, 23 had its words laid by no reading's parse).
Rule (general, read-time, any paper whose page has its clue columns' lines, fa.lost_lines): after the CPU's weak-clue pass and before the
VLM is asked, each blank light "no reading laid a clue on it" (at most LOST_LINE_MOST a page) is read again in the band of the page where
its line stands: its own line when a reader opened it on its number and count alone, else the gap between the last line of the clue of the
light before it (one that ends on a count) and the first line of the one after it, in one column of one reader, the column's width; the
gap must measure 0.8 to 5 line heights of those neighbours. Every Tesseract variant of ocr_retry reads the band; a text is kept only when
another variant prints it alike (SequenceMatcher >= 0.92), it opens on the light's number, closes on a count that fills the light, has two
words, no other clue's number inside, and survives ocr_clues.held. A light left blank stays as it was, so no page reads worse.
Due: a Gale row of a paper in fa.ALT_WINDOW_PAPERS read before the cutoff whose last verdict is not refused, still unfiled, with 1-3
blank lights, every one "no reading laid a clue on it", no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with a light no reading laid a clue on, its line read again in its own band between its neighbours' lines, for every Gale paper"
REREAD = "2026-12-01T15:17:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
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
