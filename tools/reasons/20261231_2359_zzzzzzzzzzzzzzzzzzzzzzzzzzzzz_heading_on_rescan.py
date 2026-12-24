"""Gale Telegraph pages whose "SOLUTION No. N" heading the scan code of today links and their ledger rows lack: read before
the passes that link it (tele_sol_run_on, sol_after_title) or titled by a later one. Each was scanned again by hand on
12-24 (fa.scan_anywhere) and linked the puzzle's solution grid.
Only the editions the queue would not come to by itself are named (the live plan of 12-24 held the others that
link; it did not hold 1959-11-06's).
Due: one of those editions, read before the stamp, its scan still without that number."""
from fix_reasons import Reason

TEXT = "a page whose solution heading a plain rescan links, unlinked in its ledger row"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

#: {edition: the number whose solution heading a rescan of it linked (12-24)}.
LINKS = {
    "GaleTelegraph1936UKEnglish/1936-11-18": 3464,
    "GaleTelegraph1936UKEnglish/1936-11-27": 3472,
    "GaleTelegraph1959UKEnglish/1959-11-06": 10563,
    "GaleTelegraph1962UKEnglish/1962-09-07": 11442,
}


def rescan(row):
    number = LINKS.get((row or {}).get("edition"))
    if number is None or "inputs" not in row:
        return False
    import file_archive_org_puzzles as fa
    scan = row.get("scan") or {}
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
        and number not in [s.get("number") for s in scan.get("solutions") or ()]


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
