"""FT_SOL_LOOSE (fa.FT_SOL_HEAD's shape, fa.ft_sol_titled's ACROSS fallback; read-time, outside scan(): scan keys and solution_key unchanged):
r351 cluster "no verdict/no puzzle found" of 36 Gale FT editions 1986-94 (mostly 1987), all "puzzles: [], wholeUntitled".
Shape tally of the 15 still holding no puzzle, by the cached whole-page reads (page.ch / page.en5, no image opened): 8 Tuesday-Friday
pages print the day before's heading but both readers tear its "Puzzle" word ("Pusle", "Puzle", "Pule", "Parle", "Puizle", "puze",
"Perzie", "Pele" with "No" as "Ne") or "Solution" ("Selutiea", "Soiution"), which FT_SOL_HEAD's literal "puzzle" refused; of those, 4
also print the column's ACROSS in a line with the first clue ("1 Firm support ACROSS"), no lone ACROSS line, which ft_sol_titled
required; 1 reads the heading whole but has no lone ACROSS line (1987-06-24); 3 Tuesday-Friday pages read no heading at all
(1986-02-06, 1987-09-01, 1987-11-26); 4 Mondays print "The solution to last Saturday's" with no number (1987-04-06, 10-05, 11-30, 12-21),
not numbered here. Their grid stands over the ACROSS line, a clue column's ink joined to the print round it (FT_SOL_TITLE's cause).
Rule (general, every Gale FT page of a Tuesday-Friday ft_sol_titled looks at; kept only when it titles a page scan() titled none
on): the heading is recognised by shape (a solution-like word, a short word, one word of 3-8 letters where "Puzzle" stands, "No", the
number: FT_SOL_HEAD), the number still within the paper's slack of the date's and one number only; the clue column's top is the
topmost lone ACROSS line, else the topmost ACROSS word of any line. Stamped FT_SOL_LOOSE.
Due: a Gale FT row of a Tuesday-Friday read before the cutoff with no verdict, a scan (not failed) under a current key with no puzzle,
not stamped FT_SOL_LOOSE; no older specific reason. (These rows are also due FT_LATTICE / LATTICE_TITLED; this reason ranks above them
so a read looks the heading over first, and a lattice-stamped row is not shut out.)"""
import datetime

from fix_reasons import Reason

TEXT = "Gale FT page with no title found, the day before's solution heading (its words torn) in its whole-page reads numbering the puzzle since"
REREAD = "2026-12-02T00:34:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    try:
        weekday = datetime.date.fromisoformat(str(scan.get("date"))).weekday()
    except ValueError:
        return False
    if weekday not in fa.FT_SOL_DAYS:
        return False
    if not (str(row.get("edition") or "").startswith("GaleFT") and "inputs" in row and not row.get("verdicts")
            and not scan.get("failed") and not scan.get(fa.FT_SOL_LOOSE) and not scan.get("puzzles")):
        return False
    return row.get("scanKey") in fa.current_keys(fa.GALE_FT) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
