"""BRACKET_TITLE (gale_citation.bracketed, fa.cited_settled "bracketed", fa.cited_titled, fa.bracket_stale, stamp bracketRead).
Cause: a Gale page whose index cites exactly one crossword with a grid but prints or cites no number the readers find (the Telegraph 1920s-30s
"Today's Crossword Puzzle", the Independent and the Sunday papers, a Times heading lost) stays untitled, and the date-implied count that
could stand in for it is 40-400 off before 1970. The filed puzzles around it already count it: when the nearest filed puzzle before it and
the nearest after number as many as the issues standing between them (the days of the paper's edition directories held, the filed days
among them) and the pair before and the pair after count the same way, no number was skipped or repeated, so the issue between has one
possible number. No tolerance and no calendar; a missing edition or a misfiled neighbour breaks the count and gives none.
Measured offline on filed puzzles, each left out and predicted from its neighbours (pairs either side): 65,077 right, 35 wrong, 10,018 not
bracketed over nine Gale series, the wrong ones filed one off between neighbours that agree with each other (the ftcryptic and independent
ids the numbering worker listed as suspected misfiled among them). A citation that names another number refuses the page ("contradicted");
the scan's "citedHow": "bracketed" records the source for audit.
Due: a Gale row scanned under a current key that titled none (not failed), not stamped bracketRead, whose page's index cites one crossword
with a grid and that the count numbers (fa.bracket_stale): scanned again once (its first read when it has none); pages read untitled included."""
from fix_reasons import Reason

TEXT = "Gale page whose number the filed puzzles either side count exactly (no number skipped between them) titles it, its box off the page's lattice, since"


def rescan(row):
    import file_archive_org_puzzles as fa
    return fa.bracket_stale(row)


def due(row):
    import file_archive_org_puzzles as fa
    if fa.specific_fix_reason(row):
        return False
    return "inputs" in row and rescan(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
