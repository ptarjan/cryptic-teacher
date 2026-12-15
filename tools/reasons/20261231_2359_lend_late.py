"""LEND_LATE (fa.late_lent, read_page): a page written with a light "no reading laid a clue on it" whose clue a window read after
the kept one laid. LEND_POOL lent each window the clues of the windows read before it only, so the kept window never took what
a later window (the grown one, GROW_EDGE) laid. Gale Telegraph 1958, 10072: 1-across, 9-across, 2-down, 3-down (the first lines
under the ACROSS and DOWN headings) blank in the kept first-step window (top y 3681), the grown window's cached words (top 3327)
holding "2 What a hiker takes but certainly can't take with him (4)" and "3 Owls might sit in it, but bats come from it (6)" whole in
both readers; 17 of the 173 Telegraph 1930-59 pages read 12-14 had that shape.
Fix (read-time, read_page; scan boxes and keys unchanged): after the window is chosen it is read again (columns cached) lent every
window's laid clues, lend_laid's own checks (count fills the light's cells, no group), and stands only if it scores better.
Due: a row read before the cutoff holding a light blank "no reading laid a clue on it" whose number stands in a numbered column of
a cached window but not of the reader's fullest (fa.lend_pool_due: the cached words LEND_POOL lends from)."""
from fix_reasons import Reason

TEXT = "page written with lights no reading laid that a later window of the same read laid, the kept window read again lent them"
REREAD = "2026-12-15T11:31:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return fa.lend_pool_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
