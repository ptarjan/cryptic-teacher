"""SOL_AFTER_TITLE (fa.sol_after_title / fa.titled_solutions; read-time, outside scan(): scan keys and solution_key unchanged):
12-15 sort of 2,700 answerless puzzles, group 5a "host read, no solution heading found on the page": 599 Gale FT editions (1966-76 mostly).
Measured on the cached whole-page reads (crops titles/<item>_<day>_<leaf>_page.ch|en5.json, no image opened): 307 of the 599
hold "SOLUTION TO PUZZLE No N" for the answerless puzzle's own number beside the word; 301 of them have a title on the page, and on 88
of those fa.solution_headings (the loose heading shape) read against that title finds the number, 88 not even by the run-on reader.
Cause: gale_ft_headings runs solution_headings only with the titles ft_headings found; a page titled later (ft_sol_titled,
lattice_titled, gale_clue_dated_titled, cited_titled) had no title then, so only SOLUTION's exact headings were read, and no later step
read the headings again against the title.
Rule (general, every scan with a title: kept only as added solutions): a heading whose number is one SOLUTION_LAGS before a title of
its leaf (solution_number's repairs, no other number as cheap); the grid under it is read as any heading's and checked against the
puzzle's blocks (SOLUTION_BLOCKS), lengths and crossings before an answer files. Not measured: the other Gale papers (the function reads
each paper's cached words alike, but only the FT span is set); the 210 FT pages where neither reader's text parses (heading number on
another line, or "SOLUTION TO PUZZLE" torn).
Due: a Gale FT scan under a current key with a title and no SOL_AFTER_TITLE stamp, of an edition that prints the solution of a filed
puzzle still lacking answers (solution_serving: the measured lags), read before the cutoff, and whose cached whole-page reads
(none cached: not due) give sol_after_title a heading the scan lacks (fa.sol_after_title_gains, memoised per edition); no older specific reason."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale FT page printing the solution of an unanswered puzzle, its heading read against the page's late-found title since"
REREAD = "2026-12-15T08:56:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

_MEMO = {}


def hosts():
    """{date} of the FT editions that print the solution of a filed puzzle lacking answers (solution_serving)."""
    import solution_serving as ss
    days = ss.unanswered_days("ftcryptic")  # the same list while solution_serving keeps it: the set is made once
    if _MEMO.get("days") is not days:
        _MEMO.update(days=days, hosts=set(ss.serving_counts("ftcryptic", days)))
    return _MEMO["hosts"]


def rescan(row):
    import datetime

    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (str(row.get("edition") or "").startswith("GaleFT") and "inputs" in row and not scan.get("failed")
            and scan.get("puzzles") and not scan.get(fa.SOL_AFTER_TITLE)):
        return False
    try:
        day = datetime.date.fromisoformat(str(scan.get("date")))
    except ValueError:
        return False
    return (row.get("scanKey") in fa.current_keys(fa.GALE_FT) and day in hosts()
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))
            # only where the cached page words, read as sol_after_title reads them, give a heading the scan lacks
            and fa.sol_after_title_gains(Path(row["edition"]), scan))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
