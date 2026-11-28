"""INDY_NEAR_GRID (fa.indy_near_grid): a Gale Independent page whose title spans its live grid and the clue columns set right of it
had locate_grid's largest ink under the title fused with print and other grids: the located grid lay far under the title (more
than its own height under the title's foot) and every clue window was cut from it, none from the columns. Rule: the grid a
title heads stands against its foot; the lattice (box_lattice) between the title's foot and a far located grid, its crop's
right edge cut at each ink gutter, is the live grid, read as the window "neargrid" after a poor default read and kept only
if it scores better. Due: a Gale Independent row refused "no reading parses" whose located grid is such a far one."""
from fix_reasons import Reason

TEXT = "Independent page whose live grid stood against its title, beside its clue columns, read from that grid since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependent") or "inputs" not in row:
        return False
    vs = [v for v in row.get("verdicts") or () if v.get("refused")]
    if not vs or not all("no reading parses" in str(v.get("refused")) for v in vs):
        return False
    return bool(fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
