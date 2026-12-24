"""HELD_CUT (fa.held_cut; any paper; cached words and the held file only, no scan, solution or key reads it).
Fault (12-23, audit of 16 published Telegraphs: 75 of 566 clues wrong, 46 cut): a window over the grid ended short of its DOWN
column, so every line lost its end. CLIPPED_ABOVE mends the reading, but its own reason lists 38 numbers measured by hand.
Due: a held puzzle whose own cached words show a column cut (CUT numbered lines ending at a window's edge that no wider window
has read, fa.edge_unread; or a clue lacking words both readers read on its lines, fa.lacks_printed), measured per page; read
once after the stamp. A row an older, specific reason makes due keeps it. It needs the held file: a checkout without puzzles/
raises nothing."""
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
