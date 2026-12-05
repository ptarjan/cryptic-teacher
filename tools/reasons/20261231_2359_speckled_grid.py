"""SPECKLED_GRID (trove_grid.read_grid, INKED): a light a dirty scan speckled through is a light, not a block.
Cause: read_grid took a cell whose ink spread through its whole middle as a block whatever its mirror read, and a speckled white
cell spreads as far as a block while holding 0.03-0.20 of its ink (blocks 1.0). times-23197 lost 21d's last two cells (INCISOR),
times-22989 21d's last two (EAGLE), sundaytel-38 23d's last cell (MODERN), and 19 more withdrawn grids read a white cell black
(its mirror white). A cell solid by spread now needs half the typical such cell's ink to override its mirror; no scan or
solution key moves.
Due: a ledger row with a verdict for a puzzle id listed in tools/data/speckle_grids.json, read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "grid with a speckled light read as a block (trove_grid INKED), its light cut short"
REREAD = "2026-12-31T23:59:00+00:00"  # the placeholder land_batch.sh stamps with the push time
LIST = Path(__file__).resolve().parent.parent / "data" / "speckle_grids.json"


def listed():
    return frozenset(json.loads(LIST.read_text(encoding="utf-8"))["ids"])


def due(row):
    import file_archive_org_puzzles as fa
    return (any(v.get("id") in listed() for v in (row or {}).get("verdicts") or ()) and "inputs" in row
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
