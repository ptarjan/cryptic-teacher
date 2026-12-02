"""GALE_CLUE_DATED (fa.gale_clue_dated_titled, read-time after scan_anywhere's other title steps; scan keys and solution_key unchanged).
r353 cluster "no verdict/no puzzle found", archive.org FT 1985-94 (48): 29 of 35 such dates hold a Gale FT twin (GaleFT<year>/<date>)
read wholeUntitled, e.g. 1987-04-06 (No 6,296), whose grid and clues stand clear on the page. Tally of the 22 still untitled Gale
twins of the cluster, by the cached whole-page reads (page.ch / page.en5, no image opened) and the live held neighbours:
 16 print one clue block in the reads (ACROSS, DOWN, 20+ enumerations, sentence-length clues) and have filed neighbours either side
   running unbroken: 3 Mondays (04-06, 11-30, 12-21: "The solution to last Saturday's" carries no number, so FT_SOL_HEAD never fires),
   13 Tuesday-Friday pages whose "Solution to Puzzle No." heading both readers tear or print joined to the first clue (FT_SOL_LOOSE
   is for these; this rule also numbers them, by date, when it does not).
  3 print a Christmas page's own puzzle (1987-12-24, 1988-12-24, 1994-12-24: not numbered by date),
  1 has a neighbour unfiled (1987-09-01: no implied number), 1 reads neither an ACROSS nor a DOWN word (1987-10-05), 1 has no cached
  whole-page read (1986-12-20).
Rule (general, every Gale paper numbered one an issue whose page measures this layout: GALE_CLUE_PAPERS, a Gale FT or Telegraph): on a
Monday-Saturday page scan_anywhere read whole with no puzzle after every title step (heading, lattice), the cached whole-page reads
(both page readers) print exactly one clue block, one leaf: one lone ACROSS line (or one ACROSS word where the reader joins it to the
first clue), a DOWN, 12+ enumerations, clues of median 4+ words, no Christmas/Quick/Concise word. The puzzle is numbered by its date
(implied: the filed neighbours either side run unbroken, one an issue), within the paper's slack, held for no other day; the box is
the ACROSS widened to FT_GRID_SPAN so locate_grid finds the grid over it. Kept only when it finds a puzzle (the page had none).
Measured on cached reads (no OCR): 34 of 77 untitled Gale FT 1980-99 pages and 29 of 929 untitled Gale Telegraph pages give a
block and a number (tools/data/clue_dated_gale.json).
Due: a row of tools/data/clue_dated_gale.json (a Gale FT/Telegraph edition the rule numbered on the cached reads) of Monday-Saturday
read before the cutoff with no verdict, a stored scan (not failed) holding no puzzle, a current key, not stamped galeClueDated, no
older specific reason."""
import datetime
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale FT or Telegraph page with no title found, its one clue block in the whole-page reads numbered by its date since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
LISTED = frozenset(json.loads((Path(__file__).resolve().parents[1] / "data" / "clue_dated_gale.json").read_text()))  # editions the rule numbered on the cached reads (r353)


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    rel = str((row or {}).get("edition") or "")
    if rel not in LISTED:
        return False
    if not ("inputs" in row and not row.get("verdicts") and not scan.get("failed") and not scan.get("puzzles")
            and not scan.get(fa.GALE_CLUE_DATED)):
        return False
    try:
        if datetime.date.fromisoformat(str(scan.get("date"))).weekday() == 6:
            return False
    except ValueError:
        return False
    paper = fa.paper_of(Path(rel))
    return paper.key in fa.GALE_CLUE_PAPERS and row.get("scanKey") in fa.current_keys(paper) \
        and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
