"""WINDOW_FOOT + the ringed window's CLIPPED_ABOVE + LINE_UNDER (fa.window_feet / fa.pooled_sub_cuts / fa._read_page / fa.rest_after;
read-time, cached words only, no scan, solution or key reads them).
Fault (12-23, audit of 16 published Telegraphs: 75 of 566 clues wrong, 46 cut): (1) a ringed or grown window reaches down beside the
grid, and pooled_sub_cuts measured sub-column cuts from the Quick crossword's numbers there, cutting every DOWN line over the grid
("Compensation for the / wardrobe?", 8038, 8039, 8230, 9018); (2) a window over the grid ended short of its DOWN column (CLIPPED_ABOVE,
whose due lists 38 numbers measured by hand; the ringed window had no such check); (3) edge_extended laid a cut line's longer words
ahead of the clue's own scrap of them ("settling he will settle always", 8312).
Due: a held puzzle whose own cached words show a column cut (fa.held_cut: a clue lacking a word both readers' line holds, or four
numbered lines ending at a window's edge that no wider window has read), measured per page; read once after the stamp. A row an
older, specific reason makes due keeps it."""
import functools
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose held clues lack the ends its own cached readings show cut at a column's edge, read again to the column's far edge"
REREAD = "2026-12-31T23:59:00+00:00"  # ahead on purpose: the lander stamps the push minute (UTC)


@functools.lru_cache(maxsize=None)
def cut(key, pid, read_at):
    """fa.held_cut, once a process for each read of a page (`read_at`: the row's stamp)."""
    import file_archive_org_puzzles as fa
    return fa.held_cut(key, pid)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    date = Path(str(row.get("edition"))).name
    return any(cut(f"{date}_{v['number']}", v["id"], row.get("readAt")) for v in row.get("verdicts") or ()
               if isinstance(v, dict) and v.get("id") and v.get("number") is not None and not v.get("refused") and not v.get("skip"))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
