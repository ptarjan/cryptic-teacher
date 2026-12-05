"""TELE_OVERHANG (fa.column_rule, the "overhang" window; Gale Telegraph 1949-08 pages).
Cause, of the 62 Gale Telegraph 1940s editions in filed.jsonl (read once, 12-04; 27 with a verdict): 1941-43 pages refused "no reading parses"
(11) or blank (4): the ringed-columns commits (RING_STARTS) read those; 14 untitled 1941-12/42-01 pages and 8 untitled 1949-08/09 ones
(citation "No. N across" held, scanned before cited_titled: cited_stale rescans them); and 17 of 17 read 1949-08 pages written incomplete
(1-3 lights blank, "1-down: the enumeration reads as ['2'], the grid holds 7 letters", 17 of 17 with 9-19 word boxes ending flush at their
window's right edge). The 1949 page sets ACROSS and DOWN over the grid with the DOWN list running 100-130 px past the grid's right edge to the
page's column rule (the Quick crossword under the overhang), the grid's right edge + OVERHANG its window's: every DOWN line lost its end
("5 A natural sort of firework displa(y)", "(6, 8)" left alone on the next line). The ringed window cannot read it: its DOWN heading is not
right of the grid (RING_DOWN_AT), so it refused "no clue columns over and right of the grid".
Rule (any clues-above paper, measured on the page's ink and words): a window whose right edge cuts print (window_cut) is read again with its
right edge at the printed rule closing the columns (column_rule: the first pixel column of the band inked more than twice as much as any column
twelve or more pixels from it, beyond the default edge), first of the other windows, kept only if crop_window.score reads better.
Measured offline (image only, no OCR): 1949-08-03 rule 3190 (column text to 3185, window cut 3099), 1949-08-26 rule 3837 (window cut 3733,
printed text cut mid-word "nam" at it).
Ruled out: 1943-06-08/10/11 (27, 26, 21 boxes cut too, but refused by RING_STARTS' cause; not reread here); 1949-08-09 (32 words only: no clue
block read); 1941-03 pages (no box cut).
Due: a Gale Telegraph row read before the cutoff with a verdict not refused whose puzzle is incomplete or holds a blank light or a disagreeing image."""
from fix_reasons import Reason

TEXT = "clues-above page whose DOWN column runs past the grid to the page's column rule, its window cut mid-line, read to the rule since"
REREAD = "2026-12-05T04:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(isinstance(v, dict) and not v.get("refused") and (v.get("complete") is False or v.get("blank") or v.get("imageDisagrees"))
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
