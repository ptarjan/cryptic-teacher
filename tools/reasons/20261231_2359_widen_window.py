"""WIDEN_WINDOW (fa.widen_right, the "widen" alternate window: an under-grid window whose right edge runs through a clue column is widened).
Cause, 1944-06-27 (and 1941-11-07, 1941-03-12, 1944-06-30, 1944-07-04 ...): the clue block's four columns (numbers at x 3245, 3495, 3746, 4005, pitch
250) stand wider than the grid the window is cut from (x 3212-4014; the window ends RIGHT_REACH past it, 4044), so the fourth column reached every
reader as slivers ("SO", "3T", "W", "br") and its list was lost; ch, en5 and times all read the one narrow window and refused "no ACROSS and DOWN
lists". The wide ch-only windows in the cache are probes of another grid estimate, not a first reader's parse of the real window.
Rule (general, measured, no year or paper gate): CUT or more boxes of a reading end on the window's right edge having started before it
(crop_window.cut_edge's words test), and at least two columns of clue numbers evenly pitched stand left of them: the window is widened to the next column
the pitch implies (widen_right), every reader reads that crop, and the read is kept only if it scores better than the narrow one (_read_best_windows).
Cached words: widen_right gives 4244 for 1944-06-27's window (cut at 4044; the column ends at 4240). The test is on 42 windows of the 74 Telegraph 1940s pages.
Not done: a clipped foot (the narrow window's bottom, 355 px under the grid) was not shown to be the same cut and is not widened.
Due: the ~60 unfiled Gale editions of tools/data/widen_window_editions.json (all 1940s Telegraph pages that show the slivers, then one by one round the
paper/decade groups, chosen by the cached words), read before the cutoff; the live result decides whether the other ~830 that show slivers follow."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page whose clue window cut a clue column short at its right edge, read since in a window widened to the column"
REREAD = "2026-12-05T17:51:00+00:00"  # placeholder land_batch.sh stamps with the push time
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "widen_window_editions.json"


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if rel not in set(json.loads(EDITIONS.read_text())) or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any((v.get("unfiled") or v.get("unparsed") or v.get("refused") == "no reading parses") and not v.get("skip")
               for v in row.get("verdicts", ()))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
