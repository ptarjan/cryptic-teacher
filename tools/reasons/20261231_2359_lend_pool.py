"""LEND_POOL (fa.pooled_laid, fa.lend_laid, fa.lend_pool_due; read-time, outside scan(): scan keys and solution_key unchanged, keys2 same).
Fault (23 unfiled Gale Telegraph and Sunday Times pages read 12-13 after GROW_WIDE: 142 lights "no reading laid a clue on it", 112 of them
with their number in a numbered column of a cached window, 67 on pages whose default window was kept): each window of a page is read whole
and one kept, so a clue another window laid for a light the kept one left blank was lost; lend_laid reached only the VLM's windows and only
lights the read held an entry for. Rule (any paper, any window): a window's read takes, for each blank light, the clue any window read
before it laid, when its count fills the light's cells in the grid (a whole window's clue, both readers, not one reader's line).
Due: any paper's row read before the cutoff, no older specific reason, written with a "no reading laid a clue on it" light whose number
opens a line in a cached window of a reader holding two windows or more (fa.lend_pool_due: verdicts first, then two small cached files)."""
from fix_reasons import Reason

TEXT = "page written with lights no reading laid whose numbers open a line in a cached window, read since with every window's laid clues lent to the others' blank lights of the same count"
REREAD = "2026-12-14T00:45:00+00:00"  # hand-stamped past the queue's next slice start: old code keeps reading until then


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return fa.lend_pool_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
