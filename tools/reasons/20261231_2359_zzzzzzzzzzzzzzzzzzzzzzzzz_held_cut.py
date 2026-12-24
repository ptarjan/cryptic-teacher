"""HELD_CUT (fa.held_cut / fa.cut_listed; cached words, the held file and a tracked list; no scan, solution or key reads them).
Fault (12-23, audit of 16 published Telegraphs: 75 of 566 clues wrong, 46 cut): published clues lack words the print has. The
readers' window ended short of a column (CLIPPED_ABOVE), or a sub-column cut made by the print beside the grid sliced the clue
lines (SUB_FOOT).
Due: a held puzzle that itself shows the cut: a clue listed in tools/data/cut_clue_ids.tsv (seeded from a replay of 182 pages,
each clue checked against the print) still reads as filed cut, or a clue lacks a word both readers' line of it holds and a window
also cut that line inside a word (fa.cut_in_word). Read once
after the stamp. A row an older, specific reason makes due keeps it. It needs the held file: a checkout without puzzles/ raises
nothing."""
import functools
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose held clues lack the ends its own cached readings show cut at a column's edge, read again to the column's far edge"
REREAD = "2026-12-24T05:06:00+00:00"  # ahead on purpose: the lander stamps the push minute (UTC)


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
