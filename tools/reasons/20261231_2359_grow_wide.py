"""GROW_WIDE (fa.window_grown, fa.grow_wide_due; read-time, outside scan(): scan keys and solution_key unchanged).
Fault (Gale Sunday Times 1934-09-30, 509: 10 of 34 lights "no reading laid a clue on it", all DOWN; sample of 120 unfiled Gale Telegraph and
Sunday Times 1930-58 pages read 12-12 15:00Z on: 889 such lights, 694 DOWN, 76 pages blank in DOWN alone, 63 pages holding blank numbers that
open no line in any cached window, every one of them with print running to a window edge): the DOWN list runs on in further print columns
(Sunday Times: three narrow columns under the grid, x 2417-3110) past the window's right edge. GROW_EDGE moved that edge out by a median
word's width (114 px); a page's windows stop at VLM_WINDOWS, so the step 2 and 4 reads never came, and the grown read held the same one
column. Rule (any paper): a window whose print runs to its right edge is moved out its own width, as many print columns again as it holds.
Due: any paper's row read before the cutoff, no older specific reason, written with a "no reading laid a clue on it" light whose number
opens no line in any cached window of a reader, that reader holding a window whose print runs to its right edge with no wider window of its
top left corner read (fa.grow_wide_due: verdicts first, then two small cached files)."""
from fix_reasons import Reason

TEXT = "page written with lights no reading laid whose numbers open no line in any window read, the list's print running to the window's right edge, read since with the window moved out its own width"
REREAD = "2026-12-13T20:30:00+00:00"  # hand-stamped past the queue's next slice start (~19:50Z, CT_AUTO_RELOAD=0): old code keeps reading until then


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return fa.grow_wide_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
