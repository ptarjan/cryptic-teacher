"""CROP_CUT (fa.cols_cut in crop_laid; read-time, outside scan(): scan keys and solution_key unchanged, keys2 same).
Fault (Gale Telegraph 1930s-40s, the near-whole unfiled pages): a light's number stands inside a box joined across a gutter ("well as
flowers (5)33 That bit of hair") and no reader's line opens on it, so ocr_retry.clue_lines found no line and crop_laid (which reads a
blank light's own line crop) laid nothing: cropLaid 0 of 56 rows read since it was opened to these pages. LOST_CUT cuts such boxes too, but
only in the alternate window a poor read tries, so a page one or two clues short never got it. Of 63 blank lights on pages of six
or fewer, a line opens on the number for 18 in the ch reader's columns; the cut gives a line to 6 more.
Rule (any paper): crop_laid, finding no line, cuts the line that holds the light's number inside its text (lost_numbers_inside, at its
share of the box's width), and lays the crop's reading only when it opens on that number, closes on a count that fills the light and passes
the checks of any crop reading.
Due: a row read before the cutoff, no older specific reason, written with a "no reading laid a clue on it" light whose number a cached
window's box holds inside its text where no box opens it (fa.lost_cut_due)."""
from fix_reasons import Reason

TEXT = "page written with lights no reading laid whose numbers stand inside a joined line, read since with the light's own line crop cut at its number"
REREAD = "2026-12-14T13:54:00+00:00"  # land_batch stamps the push time


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return fa.lost_cut_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
