"""JUMBO_NUMBER_GRID (tools/gale_jumbo_read.py NUMBER_GRID, gale_listener.mend_grid_numbers; scan keys and solution_key unchanged).
Fault (timesjumbo-725 773 442 769, many more): the OCR garbles a clue number of a Jumbo's list ("11" read "I" or "1", "51" read "5", "17" read "[7",
a first clue's number unread), so the line joined the clue above it, or read as no clue at all, and the light was left blank or took a run-on clue.
Rule (any page): a token that opens a line in a column of clue numbers and looks like number n is put back as n where n is the one number of its
direction the grid has between the column's numbers above and below it and the clue's printed count is the length of light n; a first clue under
a DOWN / ACROSS heading whose number was not read is given the grid's first number the same way.
Reading: as before, and where it leaves a light blank the page is read again with the rule on every column reading, the second reading kept for the
blank lights only (gale_jumbo_read.read_page_numbered).
Due: a ledger row of the pages of tools/data/jumbo_number_grid.json (the filed Jumbo pages with a blank light whose cached words the rule changes) not yet read
with NUMBER_GRID (gale_jumbo_read.number_due)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Times Jumbo page whose clue numbers the OCR garbled, read again with each number put back where the grid's numbering and the clue's count allow one reading"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
NAMES = Path(__file__).resolve().parent.parent / "data" / "jumbo_number_grid.json"


def due(row):
    import file_archive_org_puzzles as fa
    if not row or row.get("file") not in frozenset(json.loads(NAMES.read_text(encoding="utf-8"))):
        return False
    return not row.get("numberGrid") and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, blanket=True, kept=True, due=due)
