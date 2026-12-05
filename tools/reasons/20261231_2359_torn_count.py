"""TORN_COUNT (fa.torn_count_held, any paper; a filer accept rule, no scan key moves).
Cause (Gale Telegraph 1930s/1940s first reads, 12-05): a clue whose last words set a bracketed count the print wraps over its line end
("Roundheads (two words—5" with "4)" on the next line) was blanked "holds a bracket it never pairs" unless two readers printed the
bracket alike (ocr_clues.printed_alike needs two readings), so a page read by one reader lost every such clue (1942-01-13: all 4 of its
blanks; 1936-12-02, 5 of 16 small-blank pages show "(two"/"(four" kept as printed where two readers agreed, e.g. telegraph-5509's 17 down).
Rule (general, measured on the clue's text and the grid): the clue's text ends on an opening bracket whose content is a number word
(two..ten), optionally "word(s)", a dash and some of the count's figures; the figures read must fit the grid's light lengths (their sum
within them, equal once every part the number word names was read). The print itself shows the count opening, so the clue is kept as
printed (its asPrinted token, "(two"), one reader being enough. Nothing is invented from the grid.
Due (ledger row only, no file opened): a row read before the cutoff with a verdict, not refused or skipped, one of whose blank clues'
recorded refusal is "holds a bracket it never pairs" at a number-word bracket.
Not done: clues blank for "no reading laid a clue on it" beside a torn count (the second line may be what is lost); the figures a torn
count leaves are not completed from the grid."""
import re

from fix_reasons import Reason

TEXT = "page with a clue whose bracketed count was torn at the line end and refused for its unpaired bracket, kept since as the print's"
REREAD = "2026-12-05T20:21:00+00:00"  # placeholder land_batch.sh stamps with the push time
TORN = re.compile(r"\(\s*(?:two|three|four|five|six|seven|eight|nine|ten)\b[\s\w—–,.\-]*['\"]?$", re.IGNORECASE)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    for v in row.get("verdicts") or ():
        if not isinstance(v, dict) or v.get("refused") or v.get("skip") or not isinstance(v.get("blank"), dict):
            continue
        for why in v["blank"].values():
            why = str(why)
            if why.startswith("holds a bracket it never pairs: ") and TORN.search(why):
                return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
