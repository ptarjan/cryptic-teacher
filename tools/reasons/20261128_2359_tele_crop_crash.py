"""CLUES_OVER_SPAN (fa._read_window): a Gale Telegraph page "crashed: ValueError: Coordinate 'lower' is less than 'upper'" (queue
log 11-29 00:53-01:14: 1970-01-09, 1969-12-24/30/31). The clues-over-grid top (the title box's top less 10) lay at or under the
grid's top (a grid taken wider than the title's own), so rapid_lines cropped an inverted span. Fix (read-time, scan keys unchanged):
a clues-over start not above the grid's top is dropped, the page read as one without clues over it.
Due: a Gale Telegraph row with a crashed verdict of that message, read before the cutoff."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page crashed on a clues-over crop under the grid's top, read without those clues since"
REREAD = "2026-11-29T08:20:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleTelegraph") or "inputs" not in row:
        return False
    import file_archive_org_puzzles as fa
    if not any(v.get("cause") == "crashed" and "Coordinate 'lower' is less than 'upper'" in str(v.get("refused") or "")
               for v in row.get("verdicts") or ()):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
