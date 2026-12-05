"""WRONG_PAGE_HELD (independent-8918 removed): the Gale Independent 2015-05-15 puzzle was filed with 2015-05-14's text (both named
Gale doc IM4202889632), so its own page (IM4202900028) read "already held: the reading votes in cross_validate.py" (decide():
improves() refuses a reading on another grid, mend_held finds nothing to mend) and stayed unfiled. The file is deleted in the
same commit, as for ftcryptic-2287 and nation-1615, and same_scan now refuses a Gale document another number holds on any date.
A deleted file leaves its edition's last ledger row a skip with no write, which no LOST_WRITE (REREAD_LOST, 10-25) asks again.
Due: a row of EDITIONS read before REREAD."""
from fix_reasons import Reason

TEXT = "a Gale page whose puzzle file held another day's text, the file removed, read again on its own page"
REREAD = "2026-12-05T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
EDITIONS = frozenset({"GaleIndependent2015UKEnglish/2015-05-15"})


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or row.get("edition") not in EDITIONS:
        return False
    return bool(fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
