"""HELD_CLIPPED (fa.held_clipped; cached words, then the picture of a suspect page; no scan or solution key reads it).
Fault (12-24, Telegraph 1951-03-26, No 7911): every window of the page ends at x 3688 of a 3925 px page, inside the DOWN column,
so each line lost its end in both readers alike. HELD_CUT needs one window that shows the whole line, CLIPPED_ABOVE is a list
of the pages known then: neither made it due.
Rule (any paper, any year): four or more lines of a window open a numbered clue and end at its right edge, no other window of
the page reaches further, and the picture has print running on there (crop_window.clipped_edge, the test a read now makes).
On the cached Telegraphs: 36 pages of 1940-59 confirmed, none of the 1,700 of 1960-2009.
Due: a held page that shows it, read once after the stamp. A row an older, specific reason makes due keeps it."""
import functools
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose clue lines all end at the window's right edge with print running on past it, read again to the column's far edge"
REREAD = "2026-12-24T10:01:00+00:00"  # ahead on purpose: the lander stamps the push minute (UTC)


@functools.lru_cache(maxsize=None)
def clipped(edition, leaf, key, read_at):
    """fa.held_clipped, once a process for each read of a page (`read_at`: the row's stamp)."""
    import file_archive_org_puzzles as fa
    return fa.held_clipped(fa.CACHE / edition, leaf, key)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    edition = str(row.get("edition"))
    return any(clipped(edition, v["leaf"], f"{Path(edition).name}_{v['number']}", row.get("readAt")) for v in row.get("verdicts") or ()
               if isinstance(v, dict) and v.get("id") and v.get("number") is not None and v.get("leaf") is not None
               and not v.get("refused") and not v.get("skip"))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
