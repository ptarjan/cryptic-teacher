"""FT_SOL_RUN_ON (fa.ft_run_on_solutions / fa.ft_sol_run_on; read-time, outside scan(): scan keys and solution_key unchanged):
12-06 gap audit, filed Gale FT puzzles with no answers whose solution edition is on disk and read. Of 603 weekday-and-prize
"Solution N" headings of 1999-2010 pages held in the cached whole-page reads (crops titles/<item>_<day>_0_page.ch|en5.json) for an
unanswered FT puzzle, 356 of the page's solution headings for the day before and about 60 for the prize a week or fortnight
earlier were missing from the ledger scan. Cause: ft_headings' FT_SOLUTION takes "Solution N" only with nothing after the number on
the row, and the readers' rows run the next column on after it ("Solution 12,187 Tel 020 7439 0747 disappointed a little",
"Solution 10,642 Solution 10,631 returns, South"; the ch reader also glues "SOLUTION12,187"); the loose heading shape
(solution_headings: "Solution to Puzzle No N") needs its connective word. The page's own titles settle the number (the day
before's: 1 puzzle back; the prize: six issues a week less the holidays', one or two weeks back, FT_RUN_ON_LAGS).
Rule (general, every Gale FT scan with a title, kept only as added solutions): any word reading "Solution" and a number
FT_RUN_ON_LAGS before a title of its leaf, whatever follows on the row; the grid is read from the heading's box and checked
against the puzzle's blocks, lengths and crossings before an answer files. Run on the cached words: 410 of the 434 puzzles
with the heading in their words gain it.
Due: a Gale FT scan under a current key with a title and no FT_SOL_RUN_ON stamp, of an edition that prints the solution of a filed
puzzle still lacking answers (solution_serving: the measured lags), read before the cutoff; no older specific reason."""
from fix_reasons import Reason

TEXT = "Gale FT page printing the solution of an unanswered puzzle, its \"Solution N\" heading run on by the next column read since"
REREAD = "2026-12-06T02:23:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def hosts():
    """{date} of the FT editions that print the solution of a filed puzzle lacking answers (solution_serving)."""
    import solution_serving as ss
    days = ss.unanswered_days("ftcryptic")  # the same list while solution_serving keeps it: the set is made once
    if _MEMO.get("days") is not days:
        _MEMO.update(days=days, hosts=set(ss.serving_counts("ftcryptic", days)))
    return _MEMO["hosts"]


_MEMO = {}


def rescan(row):
    import datetime

    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (str(row.get("edition") or "").startswith("GaleFT") and "inputs" in row and not scan.get("failed")
            and scan.get("puzzles") and not scan.get(fa.FT_SOL_RUN_ON)):
        return False
    try:
        day = datetime.date.fromisoformat(str(scan.get("date")))
    except ValueError:
        return False
    return (row.get("scanKey") in fa.current_keys(fa.GALE_FT) and day in hosts()
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
