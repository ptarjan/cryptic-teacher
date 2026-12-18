"""LEFT_WIDE (see 20261231_2359_zzz_left_wide_tls.py): the same reread for the other papers, a sample of the ~1,800 rows that
qualify (every fa.LEFT_WIDE_SAMPLEth edition by a stable hash, ~100 pages) until the yield shows, ranked behind the TLS's.
Due: a row of any paper but the TLS refused "no reading parses" with a cached window whose print touches its left edge."""
from fix_reasons import Reason

TEXT = "page refused no reading parses with print at its window's left edge, its clue column left of the grid read from that column since (sample)"
REREAD = "2026-12-18T12:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not fa.scan_queue.read_before(row or {}, fa.scan_queue.when(REREAD)):
        return False
    return fa.left_wide_due(row, False)


REASON = Reason(TEXT, rank=3, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
