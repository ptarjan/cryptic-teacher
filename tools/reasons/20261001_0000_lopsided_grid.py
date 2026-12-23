"""LOPSIDED_GRID (fa.grid_mended, decide; read-time only, no scan or solution key moves).
Cause: grid_mended matched lights by number and refused when a held clue's number moved, but a misread cell renumbers the
lights after it (telegraph-17636, independent-4363: never mendable); and a mend that kept a held count read for the short
light was refused by the write gate while the ledger still said gridMended (times-23239 12-09, times-23431 12-06). Lights
are now carried by their cells and clues by their words.
Due: a ledger row, read before REREAD, with a verdict for one of IDS: filed grids off half-turn symmetry with a second sign
of misreading (or a mend the gate refused). Named to sort first, so these rows are not left under an older reason thousands
of places down the plan (12-22: telegraph-17659 and independent-3869, -4421, -4749 had waited since the speckle fix of
12-05 there, at places 22,000-33,000 of 44,000)."""
from fix_reasons import Reason

TEXT = "lopsided picture grid: lights carried to the reread's grid by their cells and clues by their words"
REREAD = "2026-12-23T08:09:00+00:00"  # the placeholder land_batch.sh stamps with the push time
IDS = frozenset((
    "times-22815", "times-23239", "times-23431", "ftcryptic-7672", "telegraph-17659",
    "independent-3869", "independent-4421", "independent-4749", "times-83", "times-166",
))


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("id") in IDS for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due)
