"""CITED_SOLUTIONS (fa.cited_solutions, cited_evidence_number, cited_heading_number, cited_sols_stale, stamp citedSolsRead; outside scan(), no scan key moves).
Cause: a Gale page titled by the index's citation (titleReadBy "cited", CITED_TITLE) kept no solution heading: scan() reads a page's solution headings
before any title is known, so it takes only the exact "Solution to Puzzle No N" patterns, and the lag-based reading (solution_headings: a number one
SOLUTION_LAGS before a title) never ran once cited_titled set the title afterwards. Measured on the cached whole-page and band reads, and the solution-grid
crops, of the 14 scanned 1959 Telegraph pages titled so (all `solutions: []`): 5 headings read clean or repairable ("No. 10.482" under 10,483, "16.434" for 10,484),
2 numbers torn past repair ("SOLUTION NO. 10.435", "10400" for 10,496), 2 Mondays' "SOLUTION COMPETITION OF AUG. 1-No. 10.481" (the Saturday prize nine days back,
seven numbers before the title, which no SOLUTION_LAGS number is, and a "COMPETITION OF" line TELEGRAPH_PRIZE never matched), 5 headings read with no figures at all
(the bold white-on-black "SOLUTION NO. 10,506" unread, "SOLUTIOR", "SOLUTION #O."; one page's crop shows the heading printed and unread, the number nowhere in the words).
Rule (general: every Gale paper whose page the citation titles, no year or paper gate): for each solution-shaped grid, the words standing over it in the cached
reads and the solution bands, a "solution" word among them (not the Quick's), are its heading. Its number is the printed figures when a reader read them clean as
one of the paper's measured lags before the title (SOLUTION_LAGS, HOLIDAY_LAGS, TELEGRAPH_PRIZE_LAGS, PRIZE_LAG), else the number the neighbouring issues carry for
the issue it is of: the issue before the page's day, or for a prize heading ("COMPETITION", "PRIZE") the day TELEGRAPH_PRIZE_DAYS before (their citations and the
filed puzzles, else the number the issues round that day pin, gale_citation.pinned), one of those lags before this page's number. A number that cannot be pinned
takes no heading. read_solution still checks the grid against the puzzle's blocks and lights before any answer files.
Due now: 98 scanned rows (59 unread, 39 read with no answers laid; of 108 scanned under a current key and titled by the citation); the unread pages scanned from now on
are stamped by the scan itself. A Gale row scanned under a current key and titled by the citation before this rule (no citedSolsRead stamp) whose scan holds no solution heading a lag before
its title, and that no reading laid answers on (no verdict answers, solutionFrom, gridFromSolution): scanned again once; a page read with answers keeps them."""
from fix_reasons import Reason

TEXT = "Gale page titled by the citation whose printed solution of the earlier puzzle was not read, the heading's number taken from the page or the issues before it, since"


def rescan(row):
    import file_archive_org_puzzles as fa
    return fa.cited_sols_stale(row)


def due(row):
    import file_archive_org_puzzles as fa
    if fa.specific_fix_reason(row):
        return False
    return "inputs" in row and rescan(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
