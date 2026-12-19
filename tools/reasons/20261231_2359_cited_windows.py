"""CITED_WINDOWS (fa.cited_box's cached-window heading where a page has no lattice block, fa.cited_headings' heading tail, clue_text.heading_tail; fa.cited_titled's
stamp citedWindows; scan_anywhere, outside scan(): scan keys and solution_key unchanged).
Fault (Gale Telegraph 1940-59 "nothing filed" first reads, 12-19: 177 of 2,248 first reads of the 1930s-50s; 78 of them pages Gale cites as no crossword with a grid or
no number, 12-19 names_no_puzzle's; 44 hold a cited number the neighbouring issues settle and no title, 17 of those with the page's own heading cached): the cryptic's
heading "No. 9711 ACROSS" stands at the foot of the news column to its left, so the printed line is "strip and the Gulf of Akaba. Mr. No. 9711 ACROSS" (1957-02-06;
"Industrial Correspondent No.7826 ACROSS", 1950-12-13): telegraph_loose_heading drops a line of 30 characters or more, the figures are never read, and where the ruled lines
show no lattice block cited_box gave up before it looked at any window read.
Rule (any Gale paper whose citations carry puzzle numbers, decided by the page's own text): a heading is also the tail of a long printed line, from its "No" or first figure
to its ACROSS word under 30 characters (clue_text.heading_tail), with a DOWN line at its height beside it and not on the Quick's row; and a page with no lattice block takes
the heading from the cached window reads (both readers' strips and whole-page reads) when its figures agree with the settled number. Only a page cited_box gave up on is moved.
Due: a Gale row of a CITED paper scanned under a current key, looked over by cited_titled (citedRead) before this stamp, no title, no verdict, whose number the neighbouring
issues settle (cited_settled): scanned again once, then read. No cutoff: the scan's citedWindows stamp ends it."""
from fix_reasons import Reason

TEXT = "Gale page whose cited number is settled but whose cryptic heading, run into the column before it, was never read, found since as the tail of that line or in a cached window"


def rescan(row):
    import file_archive_org_puzzles as fa
    return fa.cited_windows_stale(row)


def due(row):
    import file_archive_org_puzzles as fa
    if fa.specific_fix_reason(row):
        return False
    return "inputs" in row and rescan(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
