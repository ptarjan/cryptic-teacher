"""LISTED_SOLUTION (tools/listed_solution.py, fa.listed_solutions): the day before's answers printed as a list of words under
the day's grid ("Y'DAY'S SOLUTION. ACROSS: 1, Pathos; ..."), the wartime Daily Telegraph's way, were never linked: the
whole-page reads drop the small type. The strip under each grid is now read, and the list answers the puzzle it follows.
Due: a row under a current scan key, not looked over yet, with a title whose number follows a puzzle the series files under
the issue before and holds with no answers, and no solution heading for it, where the paper was printing lists then: it or an
issue within a few weeks shows the caption in its cached page reads or had a list linked (fa.lists_printed)."""
import datetime
from pathlib import Path

from fix_reasons import Reason

TEXT = "a page that may print the day before's answers as a word list under its grid, an unanswered puzzle's, read for one since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def follows(edition, scan, held):
    """The numbers of the puzzles `scan`'s page may list the answers of: one before a title, filed (`held`, {number: date})
    under the issue before `edition`'s (a Sunday left out), with no solution heading in the scan."""
    try:
        day = datetime.date.fromisoformat(edition.rsplit("/", 1)[-1][:10])
    except ValueError:
        return []
    before = day - datetime.timedelta(2 if day.weekday() == 0 else 1)
    have = {s.get("number") for s in scan.get("solutions") or ()}
    return [p["number"] - 1 for p in scan.get("puzzles") or ()
            if "fromSolutions" not in p and p["number"] - 1 not in have and held.get(p["number"] - 1) == before]


def rescan(row):
    import file_archive_org_puzzles as fa
    if not row:
        return False
    scan = row.get("scan") or {}
    if "inputs" not in row or scan.get("failed") or not scan.get("puzzles") or scan.get(fa.LISTED_LOOKED):
        return False
    edition = str(row.get("edition") or "")
    paper = fa.paper_of(Path(edition))
    series = fa.filing_series(paper)
    numbers = follows(edition, scan, fa.held_dates(series))
    if not numbers or row.get("scanKey") not in fa.current_keys(paper) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    for number in numbers:
        entries = (fa.held_file(series, number) or {}).get("entries")
        if entries and not any(e.get("solution") for e in entries):
            return fa.lists_printed(Path(edition))
    return False


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
