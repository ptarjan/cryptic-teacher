"""FT_STRAY_HEAD (columns(), a column right of the grid): one scrap of other print (a folio number, masthead debris) opening a clue
column, then white space over the column's own first line, kept the scrap as the whole column (the gap ended it there).
GaleFT 2004-10-21 No 11666, read offline: three print columns right of the grid, "12420.814.0" at y 4338 over the middle column's
first line at 4482, so the middle and third columns held one line each, ACROSS 1-27 parsed alone and every reading refused "no ACROSS
and DOWN lists under the grid" (about 25 of the 62 GaleFT "refused: no reading parses" rows of r331 are that message in every reader).
Fix (read-time, columns(); scan boxes and keys unchanged, solution_key 432a5818529a9b11): in the right-of-grid layout a column's
single opening line that is no heading, followed by more than the column gap of white space and then a heading or a numbered clue
line, is dropped and the column opens on its own first line. Only a one-line column that the gap used to end is changed.
Offline: 2004-10-21 refused -> 32 clues read (then "no grid": the 14x15 grid image is unread, a separate cause); 2004-11-26 and
2004-05-03 unchanged by it.
Due: a Gale FT row read before the cutoff whose verdict is refused "no reading parses" with every reading's message "no ACROSS and
DOWN lists under the grid"."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page whose clue column opened on a scrap of other print, the column read from its own first line since"
REREAD = "2026-11-29T17:36:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleFT(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        un = v.get("unparsed")
        if v.get("refused") == "no reading parses" and isinstance(un, dict) and un \
                and all(str(m).startswith("no ACROSS and DOWN lists") for m in un.values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
