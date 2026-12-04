"""RINGED_COLUMNS (fa.ringed_columns, fa.window_cut, the read-time window "ringed"; r364-style cluster "GaleTelegraph | refused: no reading parses",
Gale Telegraph 1941-11 and 1942-01: 1941-11-07, 1942-01-08, -09, -20, -27 and the pages of that print like them).
Cause: the page sets "No. 5,058 ACROSS" over four narrow justified clue columns above the grid, the fourth standing right of the grid with the
DOWN heading in it and its list running down beside the grid. The window over the grid ended a few px into that column (the grid's right edge
plus OVERHANG), so no reading held a DOWN list ("no ACROSS and DOWN lists under the grid" from every reader, no VLM ask).
Rule (general, any clues-above paper, any year, decided by the page's own words and grid box): a window whose right edge cuts through print
(crop_window.CUT boxes of a reading ending at it from inside) is read again, first of the other windows, as the block over and right of the grid:
from the title down to the grid's foot, the grid blanked, a window to each column the probe's words gutter into. Its evidence: an ACROSS heading
over the grid, a DOWN heading at or right of the grid's right edge, three or more columns, the last standing right of the grid. Kept only if
crop_window.score reads better than the default, so a page that files cannot read worse.
Due: a clues-above Gale row read before the cutoff, refused "no reading parses" with every reader's text "no ACROSS and DOWN lists under the grid",
(verdicts only, no image decoding: the pages the window serves are those whose read ends so)."""
from fix_reasons import Reason

TEXT = "clues-above page whose clue lists run on in a column right of the grid (DOWN beside it), read since as the block over and right of the grid"
REREAD = "2026-12-04T14:16:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def no_lists(unparsed):
    texts = list(unparsed.values()) if isinstance(unparsed, dict) else [unparsed]
    return bool(texts) and all("no ACROSS and DOWN lists" in str(t) for t in texts)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row) or not fa.paper_of(row.get("edition", "")).clues_above:
        return False
    return any(v.get("cause") == "no-reading-parses" and no_lists(v.get("unparsed")) for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
