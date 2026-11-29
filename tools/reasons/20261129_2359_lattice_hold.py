"""LATTICE_HOLD (fa.lattice_holding, in _read_window's not-a-grid refusal): a Gale Telegraph page refused "the ink under the title is
WxH, not a grid" where the ink is a PIECE of the page's grid (r331: 65 open rows, 1969-2000, 21 in 1970-74, 15 in 1975-79).
Shapes of the 65 (page inks from grids_on + box_lattice, cached readings, no images opened): about a third had the title box
(the Quick crossword's ACROSS, set left of the cryptic's grid in the 1969-77 layout, level with its upper rows) standing against
a lattice grid whose top lies over the title's foot, so grid_under_clues' crop (opened at the foot) took the grid's lower part
(1969-07-22: ink 618x374 of a grid 728x740, 1970-03-18: 588x570 of 848x874, 1982-10-28: the grid starting under the crop's span,
its top rows 616x456); the heading swaps (TELE_OVER, TELE_QUICK_TITLE) and LATTICE_WHOLE already mend those whose piece shares
the grid's left and foot, and they read at HEAD. The rest are stray title boxes (a word of a news column) or faint lattices.
Fix (read-time; scan boxes and keys unchanged): where a Gale Telegraph page would be refused "not a grid", the smallest square
ink of the page (0.1-0.4 of its width) showing a crossword's lattice (box_lattice) that holds the ink the title found, within
LATTICE_WHOLE_EDGE of its width, and is larger, is taken for the grid. Only a page that would be refused is moved: a page that
reads keeps its read.
Due: a Gale Telegraph row read before the cutoff, refused "the ink under the title is ... not a grid", no older specific
reason."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page refused 'not a grid' for a piece of its grid, the larger lattice grid holding that ink read since"
REREAD = "2026-11-29T17:36:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(v.get("cause") == "not-a-grid" and str(v.get("refused") or "").startswith("the ink under the title is ")
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
