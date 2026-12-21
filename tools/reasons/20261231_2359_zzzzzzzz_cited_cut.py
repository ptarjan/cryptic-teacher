"""CITED_CUT (fa.cited_box via cut_band_lines / block_cut, fa.cited_cut_stale, fa.quick_rows; scan stamp citedCut, outside scan(): scan keys and
solution_key unchanged): a Gale Telegraph page whose title was taken loosely (CITED_LOOSE_BOX: no heading with figures, so clue_block_heading puts the
heading over the first clue line a title band holds) took, on 42 of 49 traced 1950s pages, a clue line in the MIDDLE of the clue block for it, because the
band (a lattice block's far band) cut the block part-way; the read window's top stands on that title, so the block's first clues never entered the read
(1957-01-01 No 9680: the text starts "(3) 20 Continental entry", 14 of 32 lights; 430 of 601 blank lights on 64 pages current-code reads had no line in
either reader's text). Rule (any paper that reaches cited_box, no year or count): when that heading box is within a line of its band's top edge the band
directly over it is read (band_words, the same cache) and joined, again while the block still runs to the top edge, to the first gap over its first line or
the page top; the heading is taken from the joined lines when they hold the cryptic's own (cited_cut_headings: a word read as ACROSS, or the title line, that is not the
Quick's (quick_captions), with a numbered clue the first line under it in its column and a DOWN at or under its height; one so found wins over a loose box), else the
title stays what the band alone gave: no move (12-20: the clue line the cut found stood on an advert on 11 of 17 pages, on the Quick's caption on 3). Cost: one band of the block's far-band size per reader (ch, en5, times) per step, usually one step
(the heading stands 500-700 px over the cut), at most page-height/band-height steps, only for a page whose loose heading touches its band's top.
Due: a Gale row of a CITED paper under a current scan key whose title was taken loosely (citedBox) with no verdict complete (cited_cut_stale), AND whose page
id stands in tools/data/cited_cut_pages.json: the pages whose cached title-band words give block_cut true on the band that made the stored title box (no
fresh OCR; tel50_NOTES.md). Scanned again once (the scan's citedCut stamp ends the rescan), then read: the reread stays due after the stamp until a read at or after REREAD
(12-20: the first 39 rows the queue took were scanned and, the stamp having ended due(), left unread). Never a whole page. The list starts as a first ~100 pages,
the rest added by data alone once those are measured."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Telegraph page whose clue block was cut by the band its heading was looked for in (a clue line taken for the heading), the heading looked for over the cut since"
REREAD = "2026-12-21T01:11:00+00:00"  # 12-20 19:45 ABT: a row read before it is due again (the reread under the cut title)
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "cited_cut_pages.json").read_text()))


def rescan(row):
    import file_archive_org_puzzles as fa
    return str((row or {}).get("edition") or "") in PAGES and fa.cited_cut_stale(row)


def due(row):
    """Read, not only scanned: the stamp the rescan leaves ends cited_cut_stale, so due() asks cited_cut_looked, which the stamp does not
    end; a row read at or after REREAD (the reread made) is not asked (fix_reasons.cutoffs)."""
    import file_archive_org_puzzles as fa
    if str((row or {}).get("edition") or "") not in PAGES or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    return "inputs" in row and fa.cited_cut_looked(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
