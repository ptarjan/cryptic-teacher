"""CLUE_DATED (fa.clue_dated_titled, read-time after scan(): no scan key moves, solution_key unchanged).
r350 census, "no verdict/no puzzle found", archive.org Guardian 1985-89 (10) + 1995-99 (71), FT 1985-94 (49), tallied from the cached
page text (pages.json, djvu/pagetext), never images:
 Guardian 81: 69 Sunday "Guardian Supplement" (Guardian Weekly) pages: 36 print a cryptic (heading "Cryptic crossword by X", no number)
 whose reprinted daily is not held (its own read left a light blank: a dependency on the daily rows, not a reader miss; 7 of them have
 no source daily at all: 1995-10-08, 1996-12-15, 1997-08-17, 1997-11-16, 1997-11-23, 1998-02-08, 1998-02-15), 27 print only the Quick
 (heading "Quick crossword no. N") and 6 no heading, 4 of 1986 have no OCR text (djvu.txt a single page); 12 dailies hold a Quick, a
 solution or nothing (no cryptic: 1985-05-04/05-18/05-20, 1995-10-10, 1995-12-23, 1996-12-24, 1997-03-05, 1997-12-24 ...).
 FT 49: ~15 hold enumerations that are market tables (no ACROSS/DOWN: false detector hits), 8 are Christmas/Lotus/Cinephile specials
 (unnumbered series), ~22 have no crossword leaf or only OCR-empty leaves (the archive.org item lacks the leaf: refetch), and
 ~4 print an ordinary clue block (ACROSS + DOWN, numbered clues of sentence length) whose title no reader found (1985-12-02,
 1987-09-17 ...).
Rule (general, every archive.org daily numbered one an issue: FT, Guardian, Telegraph): a leaf whose text prints exactly one clue block
(a lone ACROSS and a lone DOWN line, 12+ enumerations, clues of median 4+ words, no Christmas/Quick/Concise heading) on a page no
reader titled is numbered by its date (implied: the filed neighbours either side run unbroken), within the paper's slack, filed for
no other day. Read once after the scan, kept only when it finds a puzzle (the page had none; filed pages cannot get worse).
Due (only the 42 editions of tools/data/clue_dated.json, where clue_block found exactly one block in the cached text): an archive.org FT/Guardian/Telegraph row (Monday-Saturday) with no verdict, a stored scan (not failed) holding no puzzle, not
yet stamped clueDatedRead, a current key, read before REREAD, no specific fix due."""
import datetime
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "archive.org FT, Guardian or Telegraph page with no title, its one clue block numbered by its date since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
LISTED = frozenset(json.loads((Path(__file__).resolve().parents[1] / "data" / "clue_dated.json").read_text()))  # editions clue_block found one block in (r350, cached text)


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if str((row or {}).get("edition") or "") not in LISTED:
        return False
    rel = str((row or {}).get("edition") or "")
    if not (str(scan.get("item", "")).startswith(("FinancialTimes", "TheGuardian", "TheDailyTelegraph")) and "inputs" in row
            and not row.get("verdicts") and not scan.get("failed") and not scan.get("puzzles")
            and not scan.get(fa.CLUE_DATED_READ)):
        return False
    try:
        if datetime.date.fromisoformat(str(scan.get("date"))).weekday() == 6:
            return False
    except ValueError:
        return False
    paper = fa.paper_of(Path(rel))
    return paper.key in fa.CLUE_DATED_PAPERS and row.get("scanKey") in fa.current_keys(paper) \
        and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
