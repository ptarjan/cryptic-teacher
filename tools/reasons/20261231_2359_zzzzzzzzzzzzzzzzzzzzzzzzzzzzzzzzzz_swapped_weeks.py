"""SWAPPED_WEEKS (fa_titles.swapped_weeks, fa._filed_number): a Sunday Times that printed two weekly numbers the wrong way
round keeps them as printed (No 3028 of 1984-05-27). Due, once, a row read before the stamp whose page read a number the
rule now takes for its day."""
import datetime

from fix_reasons import Reason

TEXT = "a Sunday Times page unfiled though its number and last week's were printed swapped"
REREAD = "2026-12-28T07:10:00+00:00"


def due(row):
    if not row or not str(row.get("edition", "")).startswith("GaleSundayTimes") or not row.get("verdicts"):
        return False
    import file_archive_org_puzzles as fa
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    try:
        day = datetime.date.fromisoformat((row.get("scan") or {}).get("date") or "")
    except ValueError:
        return False
    held = fa.held_dates(fa.GALE_SUNDAY_TIMES.series)
    return day not in held.values() and any(isinstance(v.get("number"), int) and fa.swapped_weeks(v["number"], day, held)
                                            for v in row["verdicts"])


REASON = Reason(TEXT, rank=2, unfiled_first=True, blanket=True, kept=True, due=due)
