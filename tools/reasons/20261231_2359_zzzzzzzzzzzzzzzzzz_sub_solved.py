"""SUB_SOLVED (fa.under_solution / fa.window_cuts / fa.read_puzzle; read-time, no scan, solution or key reads it).
Fault (12-22, nation-342, 1949-12-24): a solution box in the foot of a clue column prints last week's answers as a run-on list, whose numbers fall in
x clusters by chance; window_cuts took them for print sub-columns and cut every clue line of the column above: 14 down clues "no reading laid a clue
on it", other clues ended half way. On the cached words the cuts so measured were on 63 of the 84 failed 1940s Nation pages with a verdict.
Rule: a page left not whole whose cached words hold such a cut is read again without it, that read kept only when fewer lights are blank and no
fewer clues are read (fa.solved_better); a whole page is read as before. Any paper that prints a solution list under its clues.
Due: a written row with a blank light whose cached words give other column cuts once the solution list is left out (fa.sub_solved_due), read before REREAD:
436 rows of 83,996 on 12-22 (1,833 where any answer number counted). On 24 such 1940s pages 5 came whole, the 7 control pages as before."""
from fix_reasons import Reason

TEXT = "Page whose clue column was cut by the numbers of the solution list printed under it, read without that cut since"
REREAD = "2026-12-22T21:00:00+00:00"  # the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    return "inputs" in (row or {}) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and fa.sub_solved_due(row)


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
