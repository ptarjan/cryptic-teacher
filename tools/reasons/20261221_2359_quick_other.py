"""QUICK_OTHER (read-time alternate windows in file_archive_org_puzzles._read_best_windows via crop_window.poor; scan keys and
solution_key unchanged): a Gale page's clue list refused "the clue list is the straightforward (Quickie) set, not the cryptic"
(cause quick-set: concise_gale / quick_set, an average under QUICK_WORDS words over QUICK_CLUES clues) was not a poor read, so
no other window was tried: the window the layout chose held the page's Quickie/Concise lists while the cryptic's stood in
another. r355: 14 Gale Independent pages (2010-14 8, 2000-04 5, 1996 1; 2012-08-28, 2011-09-19: the 2011 page read 25 cryptic-
grid clues of 34 lights on 11-18, then the guard refused the same list).
Rule (general, every paper offered alternate windows, ALT_WINDOW_PAPERS, whose page measures the layout a window reads): a list
refused as the straightforward set counts as a poor read (crop_window.poor), so the layout's other windows are read for the
cryptic's list, and one is kept only if it scores better (crop_window.score: a filed puzzle beats the refusal); a page whose
every window is a Quickie stays refused. The Concise HEADING refusal is not poor (another window shows the same heading).
Due: a row of such a paper read before the cutoff with a verdict refused as the Quickie set, its number unfiled, and no
specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose clue list was refused as the Quickie set read again from the page's other clue windows, for every Gale paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(Path(rel))
    if not fa.alt_window_paper(paper) or fa.specific_fix_reason(row):
        return False
    series = fa.filing_series(paper)
    for v in row.get("verdicts") or ():
        if v.get("cause") == "quick-set" and "straightforward (Quickie)" in str(v.get("refused")) \
                and fa.filed_state(series, v.get("number")) is None:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
