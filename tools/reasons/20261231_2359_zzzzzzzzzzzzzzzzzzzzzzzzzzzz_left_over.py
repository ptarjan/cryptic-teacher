"""LEFT_OVER (fa.left_over_columns, read-time only: no scan, solution or key reads it). The 1943-47 Gale Sunday Times prints its
crossword's title over the whole block, the grid at the block's foot on the right, and the clue columns over the grid and left
of it (1943-05-16: five narrow columns; 1945-09-16: three). The layout's own window read under the grid and one column left of
it, so those rows were refused "no reading parses", or, the title box being its first word alone, "the ink under the title is
WxH, not a grid". The "leftover" window reads the block's columns after such a refusal.
Due: a Gale Sunday Times row of 1943-48 (the years the refusals were seen in) read before the cutoff, refused either way."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Sunday Times page refused, its clue columns over and left of its grid read since"
REREAD = "2026-12-25T03:38:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
YEARS = ("1943", "1948")


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleSundayTimes") or "inputs" not in row \
            or not YEARS[0] <= rel.split("/")[-1][:4] <= YEARS[1] \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.paper_of(Path(rel)).key != "galesundaytimes" or fa.specific_fix_reason(row):
        return False
    return any(v.get("cause") in ("no-reading-parses", "not-a-grid") for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
