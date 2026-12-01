"""TIDIED_WORDS (read-time alternate, fa.tidied_lines; scan keys and solution_key 432a5818529a9b11 unchanged): a clue column read
whole but for lights whose clue line is in the readers' text, none laid, because the reader's boxes carried stray print.
Two shapes, both seen on Gale Times pages (r350): (1) margin marks, single glyphs ("f", "dd", "n", "s", a stray ")") left of the
column's numbers, and a box "e : 20" that opens its number with them: 1958-07-05 (No 8793) down 16 17 18 20 blank; (2) one box that
opens a numbered clue in one column and runs across the gutter into the next column's line ("6 We are in contact . : accoutrements
(5)." x 509-1021): columns() reads a line printed across both columns as a notice and ends the column on it, so every clue under
it is lost: 1959-04-17 (No 9035) down 7 8 13 16 17 19 21 blank. Confirmed on cached reader lines: with the rule the first page's
column holds 7 to 21 and the second's "20 Traditional." opens its line.
Rule (general, any paper offered fa.ALT_WINDOW_PAPERS, tried after a poor default read and kept only if _read_best scores it better,
so a filed page cannot get worse): a box of at most two characters lying left of its column's number edge (the median left edge of
its numbered lines) by half a line height is dropped, as are leading specks of a box that reaches a clue number there; a numbered
clue's box running across a column's right edge into the next column is cut at that edge, its text at the same share of its width
(snapped to a word break), each piece going to its own column.
Due: a Gale row of a paper in fa.ALT_WINDOW_PAPERS read before the cutoff whose last verdict is not refused, still unfiled, every
blank light "no reading laid a clue on it", no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with lights no reading laid a clue on, its columns read again with margin marks dropped and a clue's box across the gutter cut there, for every Gale paper"
REREAD = "2026-12-01T23:27:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
    return bool(blank) and all("no reading laid a clue" in str(w) for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
