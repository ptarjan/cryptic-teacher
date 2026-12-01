"""COLUMN_BREAK (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): LOST_LINE's band needs the clue before a blank
light and the clue after it in ONE column of a reader, so a clue set across a column break (its head at the foot of one column, its tail
-- a line closing on a count, with no number -- at the top of the next) stayed "no reading laid a clue on it": the readers kept the
tail as a numberless orphan line above the next clue's number and lost the head. r350 (Gale Times, 90 "no reading laid a clue" rows):
by the cached RapidOCR lines, 24 lights had a count-closed orphan line above the next clue's number, of them the column-top ones
(1946-01-26, 1945-09-21, 1944-06-10, 1942-10-24, 1942-09-19, 1942-05-14) are this shape; about 50 lights have no line for their number
in the reader at all (LOST_LINE's), the rest hold the number's line whose clue no parse laid.
Rule (general, read-time, any paper whose page has its clue columns' lines, fa.lost_line_split): when lost_line_band finds no band for a
blank light, the clue before it ends on a count in one column of a reader and the clue after it opens another column whose lines above
its number (no number of their own, at most 3, each within 0.6 line heights of the next) close on a count, the head is read in the band
under the last line of the clue before it (to the next line of that column, else LOST_EDGE_LINES lines; 0.8 to 6.5 line heights) by
every Tesseract variant of ocr_retry, kept only when another variant prints it alike (as LOST_LINE), and the head joined to the tail must
open on the light's number and close on a count that fills the light. A light not so read stays blank as it was, so no page reads worse.
Due: a Gale row read before the cutoff whose last verdict is not refused, still unfiled, with 1-3 blank lights, every one "no reading
laid a clue on it", no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale page unfiled with a light no reading laid a clue on, its clue set across a column break (head at the foot of one column, tail at the top of the next) read again, for every Gale paper"
REREAD = "2026-12-01T23:27:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MOST = 3


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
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
