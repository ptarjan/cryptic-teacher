"""FOREIGN_OWNER (fa.foreign_owner, in wrong_grid and in the full read before its answers are taken): a solution grid whose
answers a filed puzzle of the series already owns at the same lights (puzzle_integrity.foreign_answers: a number within its
span, or one digit from this one's, a misread heading) is not this puzzle's, whatever number its heading was read as.
39 filed puzzles, and 4 of one-digit-off pairs (ftcryptic-3203 held 5203's, 4471 4171's, sundaytimes-3914 3911's, times-22187 22186's) held such
answers, blanked in a12a68baa2; they are read again, the grid whose heading fits (fits_lag) standing for each.
Outside scan(), read_solution and solved(): no scan or solution key moves (code_reach keys compared), so the saved solution
readings stay kept: a kept reading that gives the foreign answers again is refused at foreign_owner, not read afresh.
Due: a row read before the fix with a verdict of one of IDS."""
import edition_commit  # noqa: F401  (full_row: the last full read behind an answers-only row)
from fix_reasons import Reason

TEXT = "answers read off another puzzle's solution grid (a misread heading), cleared, read again off the grid that fits"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = frozenset("""ftcryptic-12450 ftcryptic-13067 ftcryptic-13363 ftcryptic-3203 ftcryptic-3335 ftcryptic-4471
ftcryptic-4486 ftcryptic-5085 ftcryptic-5447 ftcryptic-5537 ftcryptic-5991 ftcryptic-6753 ftcryptic-6968 ftcryptic-7277
ftcryptic-8357 ftcryptic-8494 independent-3876 independent-4401 sundaytel-113 sundaytel-1178 sundaytel-142 sundaytel-732
sundaytimes-3364 sundaytimes-3512 sundaytimes-3666 sundaytimes-3672 sundaytimes-3907 sundaytimes-3914 sundaytimes-3957
sundaytimes-3970 telegraph-18318 telegraph-20669 telegraph-22686 telegraph-22783 times-20109 times-20341 times-21707
times-22152 times-22187 ftcryptic-3413 ftcryptic-5549 ftcryptic-7625 ftcryptic-7636""".split())


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    full = edition_commit.full_row(row) or row
    return any(v.get("id") in IDS for r in (row, full) for v in r.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
