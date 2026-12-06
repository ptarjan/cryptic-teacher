"""FT_SOL_DJVU (fa.ft_djvu_solutions / fa.ft_sol_djvu; read-time, outside scan(): scan keys and solution_key unchanged).
12-06 gap audit, filed FT puzzles of 1970-93 with no answers whose solution edition (archive.org FinancialTimes item) is on disk
and read (class D: 1,140 of the 1970s, 1,148 of the 1980s). Of 21 weekday puzzles sampled with a host edition, 8 had the
heading in the leaf's own text with the print or the OCR damaged: "Solution to Puz/lc No. 5,039" (host 1982-12-02),
"Solution to Punk No. 5,957", "SOLUTION TO PUZZLE No. 2^05", "No. &176", and 3 had the heading read under a wrong number
(3,254 for 5,254; 8,104 for 6,104; 6,509 for 6,599). Cause: ft_headings' FT_SOLUTION takes only "Solution [to] [Puzzle] No. N" with
the word "puzzle" spelt out and a clean number, and archive.org leaves with text are never read from their ink. The generic
solution_at/solution_number (the Times' and Gale FT's) read all of those given the one number the page's titles imply (the day
before's; FT_RUN_ON_LAGS on a Monday or Saturday); the grid is read from the heading's box and checked against the puzzle's
blocks, lengths and crossings before an answer files. 6 of the 21 print no heading in the text at all (a number lost or a band
the text lacks): not read here.
Due: an archive.org FT scan under a current key with a title and no FT_SOL_DJVU stamp, of an edition that prints the solution of
a filed puzzle still lacking answers (solution_serving: the measured lags), read before the cutoff; no older specific reason,
and not a Saturday the FT_WINNERS rescan is still due for (it rescans through this reader too)."""
import importlib.util
import os

from fix_reasons import Reason

TEXT = "FT page printing the solution of an unanswered puzzle, its heading's misspelt word or torn number read since"
REREAD = "2026-12-06T02:23:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def hosts():
    """{date} of the FT editions that print the solution of a filed puzzle lacking answers (solution_serving)."""
    import solution_serving as ss
    days = ss.unanswered_days("ftcryptic")  # the same list while solution_serving keeps it: the set is made once
    if _MEMO.get("days") is not days:
        _MEMO.update(days=days, hosts=set(ss.serving_counts("ftcryptic", days)))
    return _MEMO["hosts"]


_MEMO = {}


def winners_due(row):
    """Whether the FT_WINNERS reason has this row due (its rescan reads the page through this reader as well)."""
    if "winners" not in _MEMO:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "20261230_0000_ft_winners.py")
        if not os.path.exists(path):
            _MEMO["winners"] = None
        else:
            spec = importlib.util.spec_from_file_location("ft_winners_for_djvu", path)
            _MEMO["winners"] = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(_MEMO["winners"])
    return bool(_MEMO["winners"] and _MEMO["winners"].rescan(row))


def rescan(row):
    import datetime

    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (str(row.get("edition") or "").startswith("FinancialTimes") and "inputs" in row and not scan.get("failed")
            and scan.get("puzzles") and not scan.get(fa.FT_SOL_DJVU)):
        return False
    try:
        day = datetime.date.fromisoformat(str(scan.get("date")))
    except ValueError:
        return False
    return (row.get("scanKey") in fa.current_keys(fa.FT) and day in hosts()
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason (and the winners one) keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None and not winners_due(row)


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
