"""FT_SOL_TITLE (fa.ft_sol_titled): a Gale FT page read whole with no title found ("puzzles: [], wholeUntitled", no verdict), r329
cluster "no verdict/no puzzle found" 1973-89: 80 rows.
Shape tally of the 80 by the page's cached whole-page reads (GaleFT<year>UKEnglish_<date>_0_page.{ch,en5}.json): 2 hold no crossword
word at all (ft_missing.tsv), 9 are Christmas pages (an unnumbered "FT CHRISTMAS CROSSWORD / SET BY CINEPHILE", left alone), 21 fall
on a Monday or Saturday, and about 46 are plain Tuesday-Friday pages: a clue column (ACROSS, 22-32 counted clues), the day before's
"Solution to Puzzle No. N" heading, and no title line in any read.
Cause (1987-12-04, 5030x7156): the puzzle's grid stands over its ACROSS line (rules read at x 402-1358, y 4358-5450, 73 px pitch,
about 1100 px square at the page's width), but its ink is joined to the print round it, so grids_on finds no grid-shaped patch (the
largest patch holds the whole text column, 1140x6400) and ocr_titles, which looks for a title band round each grid, reads nothing.
locate_grid from the ACROSS line, widened to FT_GRID_SPAN about its middle, finds it: (326, 4356, 1384, 5449), side "above".
Rule (outside scan(): scan keys unchanged): a Gale FT page of a Tuesday-Friday (puzzle minus heading is 1 on 662 of 664 filed
1980-89 pages of those days; a Saturday's page also prints the prize puzzle's solution, a Monday's is the Saturday's) that scan()
titled none on is looked over once in its cached whole-page reads: at least TELE_SOL_CLUES clue counts in each, the day before's
solution heading read by one or both readers, no other number, N+1 within the paper's slack of the date's, no Christmas word, its
box the topmost lone ACROSS word widened to the grid's span. Stamped FT_SOL_LOOKED. Offline over the 80: 18 titled (1974-88), all
18 numbers sit in the filed neighbours' run (1987-12-04 6499 between 6498 and 6500; 1988-09-20 6738 after 1988-09-07 6727); none
read in full here.
Not fixed, measured only: the two pages of the fetcher room (1984-09-08 No 5,512, 1976-04-24 No 3,062, both Saturdays: a small
crossword block on a full page). 1984-09-08's grid is found (720x714 at x 6-28%, y 51-66%) but its title bands read garbage; 1976-04-24's
grid is two patches (1014x674, 1010x412) that grids_on finds none in, one 1016x996 square once gaps of 0.0012 of the page's width
are closed, but its title bands (tiny print) read nothing: a title read at a larger scale is the next lever.
Due: a Gale FT row read with no verdict, a scan (not failed) under a current key with no puzzle, not stamped FT_SOL_LOOKED, read
before the cutoff. Its scan is stale: scanned again once, then read."""
from fix_reasons import Reason

TEXT = "Gale FT page with no title found, the day before's solution heading in its whole-page reads numbering the puzzle since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    import datetime
    scan = (row or {}).get("scan") or {}
    try:
        weekday = datetime.date.fromisoformat(str(scan.get("date"))).weekday()
    except ValueError:
        return False
    if weekday not in fa.FT_SOL_DAYS:
        return False
    if not (str(row.get("edition") or "").startswith("GaleFT") and "inputs" in row and not row.get("verdicts")
            and not scan.get("failed") and not scan.get(fa.FT_SOL_LOOKED) and not scan.get("puzzles")):
        return False
    return row.get("scanKey") in fa.current_keys(fa.GALE_FT) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
