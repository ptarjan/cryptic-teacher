"""QUARTER_BANDS (fa.quarter_reading_order, quarter_first_down, quarter_headless_order, printed_heading; read-time only, scan keys and
solution_key unchanged): a four-column page printed in bands (ACROSS over the first two columns' tops, the DOWN heading mid first column,
DOWN starting again under it in the second column) is read column by column in print order: a DOWN heading in the FIRST column with the
second column cut at its height (the 1933-07-14 page: ACROSS 23-36 stood in the DOWN list and "6" after "36" ran on into clue 36), the
headless order no longer blocked by a lower-case "down" ending a clue's line or spaced grid letters read as headings, and its cut taken at
the widest white space with lines over and under it, not a notice's gap at a column's foot (1933-03-31). A page is reordered only when its
clue numbers rise better so. No year, paper or count is named.
Offline on cached readers' words (tel30_NOTES.md, Round 4): of 506 cached titlequarters first reads, 250 change text; their lights with no clue
laid fall 4,445 -> 2,658 (replay, window by window); 19 pages reach 2 or fewer unlaid, 3 reach none.
Due: the blank, not whole, Telegraph pages whose cached-word column text the new code changes (tools/data/quarter_bands_pages.json),
read before the fix, whose latest ledger verdict is not complete."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Four-column page printed in bands (its DOWN heading mid first column, its lists mixed) read in print order since"
REREAD = "2026-12-20T18:45:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "quarter_bands_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    if str((row or {}).get("edition") or "") not in PAGES or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    verdicts = [v for v in row.get("verdicts") or () if v.get("number") is not None and not v.get("refused")]
    return bool(verdicts) and all(not v.get("complete") and v.get("blank") for v in verdicts)


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
