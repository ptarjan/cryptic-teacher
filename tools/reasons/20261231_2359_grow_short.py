"""BASE_BOTH + GROW_WIDE_LEFT (fa.optional_spent's allowance, fa.window_grown, fa.grow_short_due; read-time, outside scan(): scan keys and
solution_key unchanged, keys2 same).
Fault (Gale Sunday Times 1945-07-01 No 1070: 18 of 28 lights "no reading laid a clue on it", every reader unparsed, the ACROSS list read
(x 230-693) and the DOWN lists at x 661-1453 in no window; 1951-01-14 No 1358: 9 DOWN lights blank, every cached window cut at its left
edge): a page the readers settled a window on is read in that window first (`first`) and the layout's default after it, but the retries'
CPU allowance (optional_spent) was fixed after the first read alone: a pass of cached words costs 1 s there and 4 s in the default's read
after it, so the allowance was spent before the first optional window (the grown one, ahead of the layout's others) was tried: no grown
window was ever cached. The left edge also moved a clue number and a character where the right edge moves the window's width.
Rule (any paper): the allowance is fixed once, after the page's base reads both; a window whose print runs to its left edge is moved out
as far as one that runs to its right.
Due: any paper's row read before the cutoff, no older specific reason, written with a "no reading laid a clue on it" light whose number
opens no line in any cached window of a reader (or any blank light for the left edge) while a cached window of that reader holds print
running to an edge that no cached window containing it reaches past as far as window_grown moves it (fa.grow_short_due: verdicts first,
then two small cached files)."""
from fix_reasons import Reason

TEXT = "page written with lights no reading laid, a cached window's print running to an edge no wider window read reaches past, read since with the retries' allowance kept for the grown window and the left edge moved out as the right"
REREAD = "2026-12-14T06:00:00+00:00"  # hand-stamped past the queue's next slice start: old code keeps reading until then


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return fa.grow_short_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
