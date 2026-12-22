"""FINDER_HEADINGS (fa.finder_columns, used by fa.garbled_lines; read-time, no scan, solution or key reads it).
Fault (12-22): on a four-column page whose headings stand across the first two columns (or are cut away) the parse reads the columns in
fa.quarter_reading_order, but the close-up finders walked them as printed, where ocr_retry.clue_lines takes a line's list from the last
heading above it down the columns: the first column under no heading of its own held no light, and the second column's ACROSS lines read
as DOWN. A blank there was noted "no reader line" or "no band for this light" and never asked, though the readers' text held its line.
Rule: the finders are given the printed columns with a heading line put wherever their walk would differ from the reading order; the
tests a reply must pass are unchanged.
Due: the row was read before REREAD from a title-quarters window and left a page unfiled with no more blanks than are asked, one noted as
having no line or band (fa.finder_blind). The note does not say whether that window was reordered, so this is an upper bound."""
from fix_reasons import Reason

TEXT = "Page left blank on a clue the close-up never found under its heading in four-column print, its band looked for in reading order since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    return "inputs" in (row or {}) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
        and fa.finder_blind(row) and not fa.deferring_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
