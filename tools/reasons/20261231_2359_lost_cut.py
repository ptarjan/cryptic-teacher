"""LOST_CUT (fa.lost_cut, fa.lost_cut_due; read-time, outside scan(): scan keys and solution_key unchanged, keys2 same).
Fault (Gale Telegraph 1930s, 14% of pages file; 81 unfiled/refused/unwritten pages with "no reading laid a clue on it" lights, 679 such
lights, cached words of both readers): the recogniser's detector merges a line of one print column with the same line of the next across
the gutter ("1 A handy weapon 18 The watery end of", "Skilled work on al8 Without attention", "2lThisbitof"), so no box opens a line on the
second column's number and its light reads blank; split_across and edge_cut cut only at a window's gutter or a number edge the page's own
lines mark, and a column whose every line is joined marks none. Only 386 of the 679 numbers opened a line in any cached window.
Rule (any paper, any window): a light number no box of a reading opens a line on, found inside the text of exactly one box after other
text, as a digit or a misread stroke ("l7", "2l", "ll", "i7", read by clue_text.digits_read) before a capital, a quote or the box's end, cuts that box there at its share
of the width (the alternate window "tidied", tried after a poor read, kept only if _read_best scores it better). Measured as a pure
function on the cached words: 133 more of the 679 numbers open a line (386 to 519, 50 of 81 pages gain); Gale Sunday Times 1930-59,
57 more of 1,782.
Due: a row read before the cutoff, no older specific reason, written with a "no reading laid a clue on it" light whose number a cached
window's box holds inside its text where no box opens it (fa.lost_cut_due: verdicts first, then two small cached files)."""
from fix_reasons import Reason

TEXT = "page written with lights no reading laid whose numbers stand inside a joined line of a cached window (two print columns' lines read as one), read since with such a line cut at the light's number"
REREAD = "2026-12-14T07:20:00+00:00"  # push time + 2 h: old code keeps reading until the queue reloads


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return fa.lost_cut_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
