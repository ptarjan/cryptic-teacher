"""SOL_OVER_NUMBER (fa.solution_over_number, read by fa.sol_after_title; read-time, outside scan(): scan keys and solution_key unchanged):
12-16 recheck of 521 answerless puzzles a study found recoverable, 252 of them Gale FT puzzles whose due host's cached whole-page words
hold the solution word and the puzzle's number. fa.sol_after_title_gains, run on those hosts' last ledger scans, says 186 gain a
heading under the code as landed (the SOL_AFTER_TITLE reason is rereading them). The other 66 were looked at in the words: 29 more gain
a heading when the heading's lines are read as the print lays them out (1966-76 Gale FT, "Solution TO PUZZLE" over "No. 1,004"):
  - the heading's own line goes on with the next column's words ("Solution TO PUZZLE" | "phone circuits."), and the three words taken
    from its first never read as the heading: the fewest words that do are the heading;
  - the number line's top is half a pixel above the heading's middle ("No. 1,262" 4382, heading 4361-4404): its middle under the
    heading's middle is the layout;
  - the "No." and the number are two lines ("No." 4069, "1,505" 4069): each line under the heading is tried, not the first;
  - the heading torn to the lone word "Solution" over "No. 1,115", which solutions_over refuses as the two overlap down.
The rest print no heading with the puzzle's number on the leaf at all (a Saturday prize on another host, a title misread by a digit).
Due: the same rows as SOL_AFTER_TITLE's (a Gale scan (not the Times) under a current key with a title, of an edition that prints the
solution of a filed puzzle still lacking answers, read before the cutoff, whose cached words give sol_after_title a heading the scan
lacks) but with no SOL_OVER_NUMBER stamp: the scans SOL_AFTER_TITLE already looked over gain what its narrower reading missed. A row
the older reason is also due for stays its (specific_fix_reason)."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale FT or Telegraph page printing the solution of an unanswered puzzle, its heading read whole-line (words run on after it, \"No.\" apart) since"
REREAD = "2026-12-16T11:15:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

_OLDER = {}


def older():
    """The SOL_AFTER_TITLE reason's module: its hosts() is the one list of editions printing a missing solution."""
    if "module" not in _OLDER:
        spec = importlib.util.spec_from_file_location("reasons_sol_after_title_hosts", Path(__file__).with_name("20261229_2359_sol_after_title.py"))
        _OLDER["module"] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return _OLDER["module"]


def rescan(row):
    import datetime

    import file_archive_org_puzzles as fa
    if not row:
        return False
    scan = row.get("scan") or {}
    if not (str(row.get("edition") or "").startswith("Gale") and "inputs" in row and not scan.get("failed")
            and scan.get("puzzles") and not scan.get(fa.SOL_OVER_NUMBER)):
        return False
    d = Path(row["edition"])
    if fa.sol_after_span(d) is None:  # a paper sol_after_title reads: the Gale FT and Telegraph
        return False
    try:
        day = datetime.date.fromisoformat(str(scan.get("date")))
    except ValueError:
        return False
    paper = fa.paper_of(d)
    return (row.get("scanKey") in fa.current_keys(paper) and day in older().hosts(paper)
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))
            # only where the cached page words, read as sol_after_title reads them now, give a heading the scan lacks
            and fa.sol_after_title_gains(d, scan))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
