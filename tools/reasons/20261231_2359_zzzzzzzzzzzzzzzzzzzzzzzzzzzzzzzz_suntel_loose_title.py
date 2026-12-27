"""Gale Sunday Telegraph pages scanned with no title: the heading its reader tore off the masthead, the numbered Christmas
crosswords, the entry line beside last week's solution, and the 1961 numbers under the first filed puzzle are titled now
(fa.suntel_titled). Once titled, the row is read as a title never read (fa.unread_titles).
Due: such a row read before the stamp whose cached page reads give one number."""
from fix_reasons import Reason

TEXT = "a Sunday Telegraph page with no title, its number read from its cached page reads since"
REREAD = "2026-12-27T06:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

#: {(edition, the row's read stamp): whether it would be titled}: the queue asks every pass.
_WOULD = {}


def rescan(row):
    if not row or "inputs" not in row or row.get("verdicts") \
            or not str(row.get("edition", "")).startswith("GaleSundayTelegraph"):
        return False
    scan = row.get("scan") or {}
    if not scan or scan.get("failed") or scan.get("puzzles"):
        return False
    import file_archive_org_puzzles as fa
    if scan.get(fa.SUNTEL_LOOSE_LOOKED) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    key = (row["edition"], row.get("readAt"))
    if key not in _WOULD:
        try:
            _WOULD[key] = fa.suntel_cached_title(row["edition"]) is not None
        except (OSError, ValueError, KeyError, TypeError):
            return False
    return _WOULD[key]


REASON = Reason(TEXT, rank=1, unfiled_first=True, blanket=True, kept=True, due=rescan, rescan=rescan)
