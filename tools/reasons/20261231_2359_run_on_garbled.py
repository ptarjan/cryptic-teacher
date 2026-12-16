"""RUN_ON_GARBLED (fa.SOL_RUN_WORD, fa.SOL_RUN_NO in fa.FT_SOL_RUN, fa.FT_SOL_WORD, fa.TELE_RUN, fa.TELE_RUN_FIGURES; read-time, outside
scan(): scan keys and solution_key unchanged):
12-16 recheck of answerless Gale puzzles: run-on "Solution N" headings the readers tear ("SOLUTIO、10.211", "SOLUTION WO、10.818",
"SolutionND.11.234") were no heading to the run-on readers, which wanted "solution", then at most "no", then the number. The word is
now "solut" and up to three letters, the "No." up to three letters and marks. The number must still be one the page's titles imply
(run_on_solutions), so no other figure is taken. Applied to both papers that use run_on_solutions (FT and Telegraph).
Measured on cached words: 700 sampled Gale FT and 700 Gale Telegraph editions, headings added only by the new shapes: FT 21 (13 a day
before, 5 a fortnight before the host: the lags its answered peers print), Telegraph 46 (all the day before) and none other; 3 of the
Telegraph ones are of puzzles still lacking answers. Of the 73 Telegraph and 252 FT target ids it adds 1 (the other garbled headings
the study saw print a number other than the puzzle's).
Due: a Gale FT or Telegraph scan under a current key with a title and no RUN_ON_GARBLED stamp, of an edition that prints the solution of a
filed puzzle still lacking answers (the SOL_AFTER_TITLE reason's hosts), read before the cutoff, whose cached words give its run-on reader
a heading the scan lacks (fa.run_on_garbled_gains); no older specific reason."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale FT or Telegraph page printing the solution of an unanswered puzzle, its torn run-on \"Solution N\" heading read since"
REREAD = "2026-12-16T11:15:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

_OLDER = {}


def older():
    """The SOL_AFTER_TITLE reason's module: its hosts() is the one list of editions printing a missing solution."""
    if "module" not in _OLDER:
        spec = importlib.util.spec_from_file_location("reasons_run_on_garbled_hosts", Path(__file__).with_name("20261229_2359_sol_after_title.py"))
        _OLDER["module"] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return _OLDER["module"]


def rescan(row):
    import datetime

    import file_archive_org_puzzles as fa
    if not row:
        return False
    scan = row.get("scan") or {}
    if not (str(row.get("edition") or "").startswith(("GaleFT", "GaleTelegraph")) and "inputs" in row and not scan.get("failed")
            and scan.get("puzzles") and not scan.get(fa.RUN_ON_GARBLED)):
        return False
    d = Path(row["edition"])
    try:
        day = datetime.date.fromisoformat(str(scan.get("date")))
    except ValueError:
        return False
    paper = fa.paper_of(d)
    return (row.get("scanKey") in fa.current_keys(paper) and day in older().hosts(paper)
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))
            and fa.run_on_garbled_gains(d, scan))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
