"""TELE_LATTICE_GRID (fa.lattice_left_grid): a Gale Telegraph weekday page of 2000-09..12 refused "no reading parses" whose title
box is the cryptic's "Across" heading with its grid left of it (r323: about 10 rows). head_grid built its square at the width of
the Quick's grid taken far under the title (720 px, the cryptic's being 915) and found no ink for it, so the Quick's grid stood.
Fix (read-time, only where head_grid found no square; scan boxes and keys unchanged): the grid's own lattice (the equal runs of
dark rows and columns left of the heading, a run's width the cell) gives its edges, kept only if grid-shaped, ending within 25 px
of the heading and shaped_on.
Due: a Gale Telegraph row refused no reading parses with a Down-near-Across weekday, read before the cutoff."""
from fix_reasons import Reason

TEXT = "Gale Telegraph weekday page refused no reading parses, its grid left of the Across heading measured from its lattice since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import datetime
    import file_archive_org_puzzles as fa
    from pathlib import Path
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleTelegraph") or "inputs" not in row:
        return False
    try:
        day = datetime.date.fromisoformat(Path(rel).name[:10])
    except ValueError:
        return False
    if day.weekday() == 5 or not fa.WEEKDAY_RIGHT_DAYS[0] <= day <= fa.WEEKDAY_RIGHT_DAYS[1]:
        return False
    if not any(v.get("refused") == "no reading parses" for v in row.get("verdicts") or ()):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
