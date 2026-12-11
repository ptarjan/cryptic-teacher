"""TELE_NUMBERED_FIRST (fa.read_page's alts, fa.tele_quick_set_due; 13 Gale Telegraph weekdays 1999-10 .. 2000-08 still refused as the
Quick set after tele_pair_caption's reread, 12-11 16:30-16:45 ABT: 22936 22973 23006 23009 23015 23026 23050 23057 23090 23098 23151
23201 23211).
Cause (9 of them): no numhead band was cached after two rereads, so the numbered window (the heading over the cryptic's lists, its own
grid) was never read. The page's title is the Quick's ACROSS, whose grid has a grid right under it, so title_heads_grid put two windows
built on that title (titleover, titleheads) ahead of the numbered one, and with the default read they spent the VLM_WINDOWS (3) the page
has before the numbered window came.
Rule (any clues-above Gale paper, any year): a title that tele_title_under_quick calls the Quick's is not the base of other windows
before the numbered one: it is registered first (insert(0)), still read only after a poor default read and kept only if it scores
better. Refusals stay as strict. Also WINDOWS_REFUSED: a page none of whose windows filed keeps each window's own refusal cause
("windowsRefused"), which the Quick set's refusal of the default read had hidden (22936, 22973: numbered window read, cause unknown).
Due: a Gale Telegraph row read before the cutoff holding a puzzle refused as the Quick set whose title box lies under the cryptic's lists."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose Quick set was refused as the cryptic's, the numbered heading window read ahead of the Quick title's windows since"
REREAD = "2026-12-11T23:34:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    return bool(row) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and fa.tele_quick_set_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
