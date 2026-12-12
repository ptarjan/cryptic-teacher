"""LEFT_PRINT, GROWN_BOX (fa.window_cuts, fa.windows, fa.rapid_lines; read-time, outside scan(): scan keys and solution_key unchanged).
Fault (Telegraph 1963-10-12, 11,783: 22 of 34 lights "no reading laid a clue on it", every clue number present as a clean line start in
the cached words; of 400 sampled written pages with every blank so, 37% had them all): two causes, one page.
(a) The window's top stood at y 3685, the title box (the Quick's ACROSS under its caption, then clue_block_heading) having taken 25 across for the
clue block's heading, over lists that start at 2988. The grown read ("grow", GROW_EDGE/GROW_TOP) moved only the crop out and read the lines
over the top, but columns() cut the words into the layout's windows and dropped every one over the old top (left of the old left edge, right of
the right): the grown read laid the same 11 clues as the plain one. Rule (any paper): rapid_lines notes the edges its grown crop moved
(GROWN_BOX) and windows() moves the outer edges of the layout's windows out to them (the top never into the grid a window stands under),
columns() the foot.
(b) The grown (and any) window holds a news column left of ONE numbered list column, 12 px of white from its numbers: window_cuts cut the print
left of the first column only when a second numbered column made the window cut at all, so the article's boxes stood level with the list's
lines and merge_rows put them ahead of the clue ("makeshift 8 Jousting: perhaps at windmills?"): the row opened on no number. Rule (any
paper): the first cut is made for one column too, under the same guard (LEFT_PRINT).
Measured on the cached words of the 400-page sample (both readers' first windows): the cut changes 123 of 800 page-readers, a clue number opening
a merged line where none did in 39, in none fewer.
Due: any paper's row read before the cutoff, no older specific reason, written with a "no reading laid a clue on it" blank whose cached reads
hold that light's number opening a line in a window of one numbered column with print left of it, or in a grown window and not in the
smaller one inside it (fa.left_print_due: verdicts first, then two small cached files)."""
from fix_reasons import Reason

TEXT = "page written with lights no reading laid though their numbers stand in the cached words, a news column left of the list or the grown window's lines over the layout's edge, read since with both laid"
REREAD = "2026-12-12T14:42:00+00:00"  # hand-stamped ~25 min past the push (old code keeps reading for minutes after the queue's re-exec)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return fa.left_print_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
