"""TELE_SOL_RUN_ON (fa.tele_run_on_solutions / fa.tele_sol_run_on, the Gale FT's run-on reader made shared:
fa.run_on_solutions; read-time, outside scan(): scan keys and solution_key unchanged).
12-06 gap audit, filed Telegraph puzzles with no answers whose solution edition is on disk and read (class D, 999): in 291 the
cached whole-page reads (crops titles/<item>_<day>_0_page.ch|en5.json) of the host edition hold "SOLUTION No. N" with exactly the
puzzle's number ("SOLUTIONNo.19,134 subecttbotrddmsnd...", "SOLUTION No. 21,110 westerly strong to gale"), the next column run
on after it, and the ledger scan holds no such heading (TELEGRAPH_SOLUTION wants the number to end its line). The page's own
titles settle the number: the day before's (TELE_RUN_ON_LAGS). Run on the cached words of the 906 puzzles whose host has a
title: 235 gain the heading. The grid is read from the heading's box and checked against the puzzle's blocks, lengths and
crossings before an answer files; a Saturday prize ("PRIZE SOLUTION of MARCH 24-No.19,960") is telegraph_prize_headings' and
read nowhere here.
Due: a Gale Telegraph scan under a current key with a title and no TELE_SOL_RUN_ON stamp, of an edition that prints the
solution of a filed puzzle still lacking answers (solution_serving: the measured lags), read before the cutoff; no older
specific reason."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page printing the solution of an unanswered puzzle, its \"SOLUTION No. N\" heading run on by the next column read since"
REREAD = "2026-12-06T02:23:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def hosts():
    """{date} of the Telegraph editions that print the solution of a filed puzzle lacking answers (solution_serving)."""
    import solution_serving as ss
    days = ss.unanswered_days("telegraph")  # the same list while solution_serving keeps it: the set is made once
    if _MEMO.get("days") is not days:
        _MEMO.update(days=days, hosts=set(ss.serving_counts("telegraph", days)))
    return _MEMO["hosts"]


_MEMO = {}


def rescan(row):
    import datetime

    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (str(row.get("edition") or "").startswith("GaleTelegraph") and "inputs" in row and not scan.get("failed")
            and scan.get("puzzles") and not scan.get(fa.TELE_SOL_RUN_ON)):
        return False
    try:
        day = datetime.date.fromisoformat(str(scan.get("date")))
    except ValueError:
        return False
    return (row.get("scanKey") in fa.current_keys(fa.GALE_TELEGRAPH) and day in hosts()
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
