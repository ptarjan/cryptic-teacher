"""PAPER_LINE (read-time alternate in pale_grid.pale_read; scan keys and solution_key 432a5818529a9b11 unchanged): a grid crop
refused "only N white cells found" / "too few neighbouring white cells to measure the lattice" because its cell rules print
as pale as the paper's shading, so the lights join into one white patch. pale_read cut the crop at the 90th percentile grey,
which is the paper's line only on a page whose ink is under a tenth of its pixels; a page with more print (blocks, lettering,
heavy rules) puts the percentile inside the print and the cut separates nothing. Seen on Gale Times pages 1940-2013 (r352: 12 of
the 24 "no reading parses" rows, 1935-10-05 to 2013-12-05, "only 10..15 white cells found", "too few neighbouring white cells"),
refused again after PALE_RULES.
Rule (general, every paper: scaled_grid_read hands any such refusal to pale_read, whatever the paper): when the percentile cut
does not read, the crop is cut again at pale_grid.paper_line, the grey just under the page's own paper (the crop's modal grey
less twice the paper noise's spread above the mode); the first cut read_grid accepts wins, and read_grid's own symmetry and
lights checks still refuse a lattice that is no crossword's. A grid that read before reads as it did (the percentile cut is
tried first, and only pages refused for too few white cells reach it).
Due: a row of any paper read before the cutoff with a verdict not filed, not skipped, whose grid image was refused for too few
white cells (pale_grid.pale_whys), its number still unfiled, no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "grid refused for too few white cells read again, its crop cut at the page's own measured paper grey when the percentile cut fails, for every paper"
REREAD = "2026-12-02T00:34:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    series = fa.filing_series(fa.paper_of(Path(rel)))
    return any(not v.get("skip") and v.get("number") is not None and not v.get("wrote")
               and fa.pale_grid.pale_whys(str(v.get("imageUnread") or ""))
               and fa.filed_state(series, v.get("number")) is None
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
