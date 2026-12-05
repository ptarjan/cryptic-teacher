"""BARE_NUMBER_CUTS (fa.opening_cut: a column whose clue numbers are boxes of their own opens where those boxes align).
Cause, of the last 50 Gale Telegraph 1930-49 reads written unfiled "incomplete: N blank" (full_pass.log 12-05): the lists stand in four
sub-columns under the grid (ACROSS over the first two, DOWN over the last two), and the recognisers box a right sub-column's numbers
alone ("22", "24", "26" at x 2230-2232, their words from 2257). The gutter between the sub-columns was found by fewest crossing words
(under_quarters) at 2254, inside those numbers; opening_cut, which moves a cut left of the next column's numbers, counted a clue opening
only as one box holding number and capital ("22 Specimen"), so it left the cut, and the numbers went into the left sub-column's rows
("Kind of sickness 24 not unknown on 26 its latter half"), the right sub-column's clues blank (1932-10-24's 21-37 across: 17 of 38).
Rule (general, measured, no year or paper gate): when no such opening aligns, the cut is sought again with bare number boxes counted
(column_start(bare=True), the Independent's OPEN_NUMBERS), and moves one pixel left of the leftmost of them. On the cached words of
1932-10-24 the cut moves 2254 -> 2222 and 22-37 across land in their own column with their numbers.
Not fixed by this: a recogniser box that joins two sub-columns' rows ("1This creature must2l Musical") and glued numbers ("ofli9").
Due: a Gale Telegraph row read before the fix that wrote a puzzle unfiled with a light blank."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose right-hand clue sub-columns have numbers boxed alone, the four columns cut left of those numbers since"
REREAD = "2026-12-31T23:59:00+00:00"


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(isinstance(v.get("blank"), dict) and v["blank"] and v.get("unfiled") and not v.get("refused") and not v.get("skip")
               for v in row.get("verdicts", ()))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
