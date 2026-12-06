"""INDY_SOL_DAY (fa.indy_day_solutions / fa.indy_sol_day, the scan's own independent_day_solutions run on the cached whole-page
reads; read-time, outside scan(): scan keys and solution_key unchanged).
12-06 gap audit, filed Independent puzzles with no answers whose solution edition is on disk and read (class D, 604): the page
prints the day before's grid under "Yesterday's solution" (a Saturday's also last Saturday's, "Last Saturday's solution")
with no number, and the ledger scan holds no heading: its band reads never held the caption, while the cached whole-page
reads (crops titles/<item>_<day>_0_page.ch|en5.json) do ("sterday's solution Villeneuve dismissed ..."). The page's own
title settles the number (SOLUTION_LAGS 1 and 6 before it). Run on the cached words of the 558 puzzles whose host has a
title: 459 gain the heading (wd 0-5: 52, 55, 80, 76, 128, 68); the other 99 hold a title misread (5 for 1,161) or no
caption in the words. The grid is read from the caption's box and checked against the puzzle's blocks, lengths and crossings
before an answer files.
Due: a Gale Independent scan under a current key with a title and no INDY_SOL_DAY stamp, of an edition that prints the
solution of a filed puzzle still lacking answers (solution_serving: the measured lags), read before the cutoff; no older
specific reason."""
from fix_reasons import Reason

TEXT = "Gale Independent page printing the solution of an unanswered puzzle, its \"Yesterday's solution\" caption read since"
REREAD = "2026-12-06T02:23:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def hosts():
    """{date} of the Telegraph editions that print the solution of a filed puzzle lacking answers (solution_serving)."""
    import solution_serving as ss
    days = ss.unanswered_days("independent")  # the same list while solution_serving keeps it: the set is made once
    if _MEMO.get("days") is not days:
        _MEMO.update(days=days, hosts=set(ss.serving_counts("independent", days)))
    return _MEMO["hosts"]


_MEMO = {}


def rescan(row):
    import datetime

    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (str(row.get("edition") or "").startswith("GaleIndependent") and "inputs" in row and not scan.get("failed")
            and scan.get("puzzles") and not scan.get(fa.INDY_SOL_DAY)):
        return False
    try:
        day = datetime.date.fromisoformat(str(scan.get("date")))
    except ValueError:
        return False
    return (row.get("scanKey") in fa.current_keys(fa.GALE_INDEPENDENT) and day in hosts()
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
