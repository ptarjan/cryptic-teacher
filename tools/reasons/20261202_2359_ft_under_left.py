"""FT_UNDER_LEFT (fa._read_window "underleft" alt, read-time in read_page; scan boxes and keys unchanged): a Gale FT page whose grid
stands left of its title, with no clue columns right of it, refused "no reading parses" (r336: GaleFT 1970-79, 16 of the 33 rows of
that cluster, 1973-05 to 1978-01).
Cause (cached page text, 1974-12-17 No 2,656): the grid stands at the page's left edge (x 260-980, a third of its width from the
edge), the title right of it, so locate_grid says "left" and the layout reads the two columns LEFT of the grid (window x 0-255: no
print there; right_columns found none right of it). The lists stand in narrow columns UNDER the grid (x 237-980, y 3750 down), and
the page's ordinary under-grid windows were never tried: "plain" is only an alt where right columns were found.
Rule (general, read-time): where the layout reads a grid left of its title as columns beside it and found no columns right of it,
the ordinary two columns under the grid are read as the window after the layout's, kept only if crop_window.score is better, so
a page that files is untouched. 1974-12-17 reads 28 of 28 lights' clues from it (was refused).
Due: a Gale FT row read before the cutoff with a verdict refused "no reading parses" and no older specific reason."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page with its grid left of its title refused no reading parses, its columns under the grid read since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleFT(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(v.get("refused") == "no reading parses" for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
