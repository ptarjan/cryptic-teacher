"""SOLUTION_FAR_LAG (fa.solution_sources / solution_reach / fits_lag): a solution heading serves a puzzle only where its
edition's date is within a plausible lag of the puzzle's. solution_sources took the first heading per number from any
date, so a heading misread as another puzzle's number gave that puzzle a whole stranger's grid (the 1996-02-09 FT's 8988,
read 8388, gave ftcryptic-8388 of 1994-02-24 its grid; the right heading is 1994-02-25 leaf 27). The bound is the longest
of the measured lags (SOLUTION_LAGS, HOLIDAY_LAGS, PRIZE_LAG, CHRISTMAS_PRIZE_LAG, CHAMPIONSHIP_LAGS,
TELEGRAPH_PRIZE_LAGS) in days of a six-issue week plus a week (21 days after, a week before), or a week of the date of a
puzzle SOLUTION_LAGS after it (the monthly TLS prints in the next issue). Among headings sharing a number the one that
fits stands. Due: a row with a verdict listed in tools/data/solution_far_lag.json (408 filed puzzles of every paper whose
solutionFrom edition lay outside that bound, off the ledgers), read before the fix: its answers are read again off the
solution heading that fits. Outside scan() and read_solution: no scan or solution key moves."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "filed from a solution heading dated far from its puzzle, read again off the heading that fits"
REREAD = "2026-12-03T22:24:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = Path(__file__).resolve().parent.parent / "data" / "solution_far_lag.json"


def ids():
    if not hasattr(ids, "set"):
        ids.set = frozenset(json.loads(IDS.read_text()))
    return ids.set


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not any(v.get("id") in ids() and v.get("solutionFrom") for v in row.get("verdicts", ())):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def waits(pid, row):
    """Listed, and its edition not read since REREAD (a slim ledger row: readAt only)."""
    import scan_queue
    return pid in ids() and scan_queue.read_before(row, scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, corrects=True, solution_fix=True, kept=True, due=due,
                waits=waits)
