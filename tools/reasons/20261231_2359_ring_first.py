"""RING_FIRST (fa.ring_unread, _read_page's VLM ask, _read_best_windows' caps; read-time, outside scan(): scan keys and solution_key unchanged).
Fault (Gale Telegraph 1941-47, about 52 of the 1,703 unread 1940s pages measured by hand, every shape of them): four clue columns over the grid, the
DOWN list in the fourth, right of the grid; every reader "no ACROSS and DOWN lists under the grid". The ringed window (the block over and right of the
grid, RINGED_COLUMNS) reads them, and it was never shown or never won:
1) the default window's VLM asks were spent first (its columns end before the DOWN list, so the model read the same short lists and answered no DOWN),
   and the pass ended with the ringed window unread (1943-06-11: no ringed crop ever cached, 4,839 px wide so shaped_on fails and the page took the
   default window; 1942-01-13: the ringed words cached, the live read still refused);
2) the loop's VLM_WINDOWS cap and the optional share counted the ringed window as one more poor window, so it was cut off behind the windows read before it;
3) the sides window's ring gate looked only for a cut edge (window_cut), not for the missing DOWN heading (down_unread) that a sliver of print hides.
Rule (any clues-above paper, decided by the page's words): a window whose words hold an ACROSS heading and no DOWN heading, with the ringed window
findable (ringed_columns), is not shown to the VLM; the ringed window is read next (the sides window queues it on that sign as well), is not counted
among the VLM_WINDOWS or cut off by the optional share, and is shown to the VLM in its turn. Kept only if crop_window.score reads better.
Due: a row of a clues-above paper read before the cutoff whose last verdict is refused "no reading parses" with a reader reporting "no ACROSS and DOWN lists"."""
from fix_reasons import Reason

TEXT = "clues-above page refused no ACROSS and DOWN lists, its ringed window (columns over and right of the grid) read since before the VLM is asked of the window that lacks the DOWN list"
REREAD = "2026-12-14T13:54:00+00:00"  # land_batch stamps the push time


def due(row):
    import file_archive_org_puzzles as fa
    from pathlib import Path
    rel = (row or {}).get("edition") or ""
    if not rel or not fa.paper_of(Path(rel)).clues_above or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(isinstance(v, dict) and v.get("refused") == "no reading parses"
               and any("no ACROSS and DOWN lists" in str(r) for r in (v.get("unparsed") or {}).values())
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
