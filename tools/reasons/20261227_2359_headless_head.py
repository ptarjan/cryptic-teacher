"""HEADLESS_HEAD (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): LOST_EDGE's first-light band opened under the
column's own ACROSS/DOWN heading line, so a column whose window opens on its first clue (heading above the window top, or cut) stayed
"no reading laid a clue on it" for the list's first light. r362 GaleTimes "no reading laid a clue on it" 54 -> 96: 42 newly counted rows, all
reread 12-01..12-03 by the then-new reasons (NUMBERLESS_ANY, LOST_EDGE, LISTS_OVER_ANY, GARBLED_LINE) with the same or fewer blanks, none
worse in bulk (the rows left the due list when their reread stamped, the ledger rows are unchanged): not a regression. Likewise "pending: no
grid" 1 -> 26 (rows last read in October, LATTICE_GRID / UNSURE_COUNTS reread them without gain) and "a word misread as a name" 5 -> 21
(GARBLED_LINE reread them): not regressions. About half the 42 blank rows hold ONE blank light with clues = lights - 1 (a clue absent from every
reader), 8 of them the list's first light ("1-across"), the cached reader text there showing the clue's lines leading the column without
its number (1960-01-14: "Thequalityof Van / Tromp ? (5, 7)." over "9 They have an eye").
Rule (general, read-time, any paper whose page has its column lines, fa.lost_line_band): a direction's first light whose column holds no
heading line over the first numbered clue takes, as its band, the lines above that clue down from the column's own top line; the same gap
measure (0.8 to 5 line heights), agreement of two Tesseract variants, number-led text, a count that fills the light and held words apply, so
a light left blank stays as it was and no page reads worse.
Due: a Gale row read before the cutoff, not refused, unfiled, 1-3 blank lights all "no reading laid a clue on it", the list's first light
(number 1) among them, no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with its first light no reading laid a clue on, the column's lines above its first numbered clue read again in one band, for every Gale paper"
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
        and any(str(lid).split("-")[0] == "1" for lid in blank)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
