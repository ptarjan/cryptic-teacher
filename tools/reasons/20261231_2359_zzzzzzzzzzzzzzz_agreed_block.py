"""AGREED_BLOCK (fa.numbered_blocks / fa.agreed_blocks / fa.agreed_laid; read-time, no scan, solution or key reads it; any counted paper).
Fault (12-22, 537 blank clues of 374 Gale Telegraph 1940-59 pages one or two blanks short): a clue printed under its number, read alike by
the VLM and an OCR reader, stayed blank because the list parse or the vote lost it (a heading mid-column, a number both directions carry, a
list the grid refused over another light, two clues opening on the same words voted into each other).
Rule: a blank light is laid the lines under its number when the VLM and an OCR reading of one window print them alike, closing on a count
that fills the light, unless they are another light's clue or the write gate refuses them. Two OCR readings alone are not enough.
Due: the row was read before REREAD and the rule itself, run on the reading texts kept of that page and its unfiled copy, fills the page
whole and the copy passes the write gate (fa.agreed_block_due). Only those pages are reread: on the pages with a blank and kept texts it
makes about 1 in 100 whole, too few for a wider reread. LOST_TEXT keeps its newest files, so an old page can drop out of this reason."""
from fix_reasons import Reason

TEXT = "Page left blank on a clue its VLM and OCR readings print alike under its number, filling it whole since"
REREAD = "2026-12-22T16:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    return "inputs" in (row or {}) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
        and fa.agreed_block_due(row) and not fa.deferring_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
