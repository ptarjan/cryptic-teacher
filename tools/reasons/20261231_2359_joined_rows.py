"""JOINED_ROWS (fa.joined_window in _read_window_routed; read-time, no scan key moves).
Fault (times-1756 1935-09-28, times-2160 1937-01-18, times-2111 1936-11-19, and 15 more withdrawn Times puzzles): the print
sets four narrow clue columns under the grid; the default window read them as two, so each reader's rows ran across two print
columns and columns() joined them into one line ("1 Sea dogs, who go [15Makeaminutesub-" over "thepace (two words) division (7)."), and
the clues took the neighbouring column's words (15a "Make a minute sub the pace (two words) division", 4d "... is about half-way
moving scenes two down in the family words", 2111's 25a "All the same he on the field two might be particular words"). Every
light was laid, so the page was never poor and no other window was tried; quarters were offered only to pages measured by the
ink or by year (QUARTER_1935), and 2160/2111 measure no ink gutters (quarter_gutters False).
Rule (any Gale page, no year gate): when every RapidOCR reader's lines in the default window hold at least JOINED_LINES lines
with a second clue's number after other text (and JOINED_SHARE of the numbered lines), and the four columns cut at the words' own
gutters (under_quarters) each hold numbered clues, those four columns are the default window and the two-column cut is the first
alternative (read, and kept only if _read_best scores it better).
Due: the editions of tools/data/joined_rows_editions.json (the 17 Times puzzles withdrawn for garbled clues and times-1185), read
before the fix."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Times page whose four clue columns were read as two, rows of neighbouring columns joined into one clue, read in four columns since"
REREAD = "2026-12-04T09:50:00+00:00"  # read before the held file could take the reread's clean clues (glue_mended)
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "joined_rows_editions.json"


def editions():
    if not hasattr(editions, "set"):
        editions.set = frozenset(json.loads(EDITIONS.read_text(encoding="utf-8")))
    return editions.set


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row or row["edition"] not in editions():
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
