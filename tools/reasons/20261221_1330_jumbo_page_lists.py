"""JUMBO_PAGE_LISTS (tools/gale_jumbo_read.py PAGE_LISTS; scan keys and solution_key unchanged).
Fault (timesjumbo-964 989 991 999): a Jumbo page whose clue numbers print no stop had lights whose list was not found, filed
all the same, and a light whose cryptic clue read badly took the Concise's clue or count of its number.
Rule (any page): the page's own columns tell the Concise's lists from the cryptic's, and a light with the Concise's clue is asked again.
Due: a ledger row with an unproven light, not yet read with PAGE_LISTS (gale_jumbo_read.page_lists_due), by that property, no page list."""
from fix_reasons import Reason

TEXT = "Times Jumbo page read with lights whose list was not found, so the Concise's clue could stand on a light, read again with the page's own columns"
REREAD = "2026-12-21T13:30:00+00:00"


def due(row):
    import file_archive_org_puzzles as fa
    import gale_jumbo_read as gj
    return gj.page_lists_due(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, blanket=True, kept=True, due=due)
