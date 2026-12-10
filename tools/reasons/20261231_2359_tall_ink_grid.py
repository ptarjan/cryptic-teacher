"""TALL_INK_GRID (fa.squares; read_solution reaches it: solution_key and solved()'s code pinned, scan keys
unchanged): a solution grid with a caption, photo or text column under it was refused "the ink under the heading is WxH" when its
largest ink was taller than 1/0.6 of its width, though the grid is the top `width` of that ink.
12-10 audit of the Telegraph's and Sunday Telegraph's puzzles that were read and still hold no answers (1,197): 268 solution grids
refused this way, 142 of them 200-800 px wide and 0.4-0.6 wide over tall (3NNx5NN, 1963-76), the rest too small, wide or thin to
be a grid. Rule (measured on the page, every paper, no year gate): squares() now cuts any ink box taller than wide (no floor on its
width over height: the 0.4 first tried was a guess, the box's 200-800 px width and the blocks check decide) to its width off the top (the bottom, above a heading); the cut is read like every other square and
stands only by its blocks against the puzzle's (SOLUTION_BLOCKS), and its answers by their lengths and crossings.
Due: a row (the edition's last full read) read before the cutoff with a verdict, not written, whose solution was refused with an
ink box 200-800 px wide (fa.REFRAME_SIDES) and taller than SQUARE_FAR's floor allowed before (any width over height under it); no older
specific reason."""
import re

from fix_reasons import Reason

TEXT = "page whose printed solution grid was refused as a tall ink box (grid with a caption or text under it), now cut to its square top"
REREAD = "2026-12-10T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
TALL_REFUSED = re.compile(r"the ink under the heading is (\d+)x(\d+)")


def tall_refusal(verdict):
    """Whether `verdict`'s solution was refused for an ink box squares() now cuts: REFRAME_SIDES wide, taller than wide."""
    import file_archive_org_puzzles as fa
    got = TALL_REFUSED.search(str(((verdict or {}).get("solution") or {}).get("refused") or ""))
    if not got or (verdict or {}).get("wrote"):
        return False
    w, h = int(got.group(1)), int(got.group(2))
    return fa.REFRAME_SIDES[0] <= w <= fa.REFRAME_SIDES[1] and w < h and w / max(h, 1) < fa.SQUARE_FAR[0]


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    return any(tall_refusal(v) for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due)
