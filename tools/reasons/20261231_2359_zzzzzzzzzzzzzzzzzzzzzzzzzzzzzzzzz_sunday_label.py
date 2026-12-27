"""SUNDAY_LABEL_NEXT (fa.sunday_label_titled, fa._filed_number): Gale Sunday Times pages titled with last week's number,
and pages refused while another file stood under their number (57c0c6b097f's 12, put back by b8488daffa3).
Due, once, a row read before the stamp whose day holds no filed puzzle: its ACROSS label reads one over the stored title
and no puzzle holds that number (scanned again: 1978-01-15 2757, 01-08 2756, 08-13 2785, 11-19 2799), or it was refused
"No N is already filed for" a day and no puzzle holds N now (1978-07-30, 2783)."""
import datetime

from fix_reasons import Reason

TEXT = "a Sunday Times page unfiled though its number is free: its ACROSS label one over the title read, or refused as taken"
REREAD = "2026-12-27T07:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

#: {(edition, the row's read stamp): whether the label rule would retitle it}: the queue asks every pass.
_WOULD = {}


def _unfiled(row):
    """(scan, its one title, its day, {number: date} held) of `row`, a Sunday Times read before the stamp whose day holds no
    filed puzzle; else None."""
    if not row or "inputs" not in row or not str(row.get("edition", "")).startswith("GaleSundayTimes") or not row.get("verdicts"):
        return None
    scan = row.get("scan") or {}
    titles = [p for p in scan.get("puzzles") or () if "fromSolutions" not in p]
    if scan.get("failed") or len(titles) != 1:
        return None
    import file_archive_org_puzzles as fa
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return None
    try:
        day = datetime.date.fromisoformat(scan.get("date") or "")
    except ValueError:
        return None
    held = fa.held_dates(fa.GALE_SUNDAY_TIMES.series)
    return None if day in held.values() else (scan, titles[0], day, held)


def rescan(row):
    got = _unfiled(row)
    if got is None:
        return False
    import file_archive_org_puzzles as fa
    _scan, title, day, held = got
    key = (row["edition"], row.get("readAt"), title["number"])
    if key not in _WOULD:
        _WOULD[key] = fa.sunday_label(fa.CACHE / row["edition"], title["leaf"], day, title["number"], held) is not None
    return _WOULD[key] and title["number"] + 1 not in held


def due(row):
    if rescan(row):
        return True
    got = _unfiled(row)
    if got is None:
        return False
    import file_archive_org_puzzles as fa
    _scan, title, _day, held = got
    n = title["number"]
    if n in held:
        return False
    if title.get("titleReadBy") == [fa.SUNDAY_LABEL_TITLE]:
        return n not in {v.get("number") for v in row["verdicts"]}  # retitled, the label's number not yet read
    return any(f"No {n} is already filed for " in str(v.get("refused")) for v in row["verdicts"])


REASON = Reason(TEXT, rank=2, unfiled_first=True, blanket=True, kept=True, due=due, rescan=rescan)
