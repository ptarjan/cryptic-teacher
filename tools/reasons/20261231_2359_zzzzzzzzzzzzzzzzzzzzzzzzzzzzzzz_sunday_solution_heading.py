"""Gale Sunday Times pages titled with last week's number off the "CROSSWORD No. N-1" over its solution, and refused as
breaking the weekly run: fa.sunday_solution_titled now titles them off their clue column's "ACROSS No. N" label.
Due: such a row read before the stamp whose cached page reads print the label; and, scanned but not yet read, one whose
new title no verdict has read."""
from fix_reasons import Reason

TEXT = "a Sunday Times page titled off last week's solution heading, its ACROSS label giving the weekly run's number"
REREAD = "2026-12-27T06:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

#: {(edition, the row's read stamp): whether the label rule would title it}: the queue asks every pass.
_WOULD = {}


def _refused(row):
    """`row`'s scan when every verdict of it is a number-date refusal breaking the weekly run, read before the stamp; else None."""
    if not row or "inputs" not in row or not str(row.get("edition", "")).startswith("GaleSundayTimes"):
        return None
    verdicts = row.get("verdicts") or ()
    scan = row.get("scan") or {}
    if not verdicts or scan.get("failed") or not all(v.get("cause") == "number-date-mismatch" for v in verdicts):
        return None
    import file_archive_org_puzzles as fa
    if not any(fa.SUNDAY_RUN_BREAK in str(v.get("refused")) for v in verdicts):
        return None
    return scan if fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) else None


def rescan(row):
    scan = _refused(row)
    if scan is None:
        return False
    import file_archive_org_puzzles as fa
    if scan.get(fa.SUNDAY_LABEL_LOOKED):
        return False
    key = (row["edition"], row.get("readAt"))
    if key not in _WOULD:
        try:
            _WOULD[key] = fa.sunday_solution_titled(fa.CACHE / row["edition"], scan) is not None
        except (OSError, ValueError, KeyError, TypeError):
            return False
    return _WOULD[key]


def due(row):
    if rescan(row):
        return True
    scan = _refused(row)
    if scan is None:
        return False
    import file_archive_org_puzzles as fa
    return bool(scan.get(fa.SUNDAY_LABEL_LOOKED)) \
        and not {p["number"] for p in scan.get("puzzles") or ()} & {v.get("number") for v in row["verdicts"]}


REASON = Reason(TEXT, rank=2, unfiled_first=True, blanket=True, kept=True, due=due, rescan=rescan)
