"""TITLE_QUARTERS_UNDER (fa._read_window; read-time, any paper whose title-over-grid page sets its clue lists in four columns under the grid).
Fault (Gale Telegraph 1930-31, first reads: 1614 of 1930-12-01 read 10 of 28 clues, 1725 of 1931-04-13 read 6 of 32 and refused "all 32 clues are
blank"): the window "titlequarters" (offered only where the ink under the grid holds the three gutters of four clue columns, quarter_gutters)
went through right_or_over() like a default window. right_columns() took the advert column beside the grid for two clue columns
(x 1360-2136 for a grid at x 597-1315), so the window was those two adverts and the two columns after them; the four columns under the grid
were never cut (split None, quartered False) and vlm.boxes() refused the adverts as prose, so the image reader was asked for none of the page's
real columns. 6 of the 8 first reads replayed with the cached readers read the strip, not the columns.
Rule: a window offered on the ink evidence of four columns under the grid has no strip right of the grid and no third column over it (no
threshold, no paper or year). 1614 then reads 16 of 28 clues (agreed 15 against 1) from the two plain readers alone, before any image-reader ask.
Due: a row read before REREAD whose last verdict names the window titlequarters (or titlequartersheads) and holds a blank light or refused it, and is
not complete."""
from fix_reasons import Reason

TEXT = "Telegraph page of four clue columns under its grid read as the advert strip beside the grid (the print right of the grid taken for two clue columns), the four columns cut under the grid since"
REREAD = "2026-12-19T10:40:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
KINDS = ("titlequarters", "titlequartersheads")


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    if not any((v.get("window") in KINDS and v.get("blank")) or any(k in KINDS for k in (v.get("windowsRefused") or ()))
               for v in row.get("verdicts") or () if not v.get("complete")):
        return False
    if fa.deferring_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
