"""UNDER_OVERHANG (fa.under_overhang, any page whose clue column runs on in columns under the grid): the first column is cut at the second
column's left edge only where the second column stands, under its first numbered line; over that line its lines run on to the grid.
Cause, Gale Sunday Times 1965-02-07 (sundaytimes-2088; the same cut in 342 of the 418 pages whose under-grid columns were read): the
first column's numbers at x 2510 and its lines to x 3057, the second column's numbers at 2952 (its first line under the grid's foot,
y 4557), the grid from 3102. sunday_times_under took the second column's left edge less 8 (2952) as the gutter for every row, and the
first column's window ended 30 px past it: each line of the first column was cut through its last words ("Spectacles that bring tears to
| the eyes ?", "A country of young men, according | to Emerson.", "Take a miner's | wedge, then obtain a | what-d'ye-call-it."), 21
clues of 29 lost words, the cut halves going to the second column (whose top is the grid's foot) or to no column. No window edge was
cut, so EDGE_CUT_WINDOW's test (boxes ending on the window's right edge) never saw it.
Rule (general, measured, no year or paper gate): CUT or more boxes (crop_window.CUT) of the under-grid reading stand over the row where the
later columns' numbered lines begin, start left of the second column's edge and end beyond it and its slack, short of the grid: the
rows over that row are the first column's alone and read to the grid (columns(): no cut at the gutter, no notice test across it). The read
since sets verdict "underWide", and a held clue the older read cut takes back its words when every held token stands in the reread's clue in
order (a line-end hyphen's halves as the start or end of the whole word) and the words it gains are all dictionary words (line_ends_restored).
Due: a row read before the cutoff, no specific fix due, with a verdict whose cached probe and under windows (CROPS/rapid, the grid's crop
for its foot) show that overhang. Measured on the cache, not by year. A page that filed cannot read worse: the reread's clues replace a held
clue only through corrects()."""
import functools
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page whose first clue column ran past the second column's left edge, its lines cut through their last words there, read since to the grid over the second column's top"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


@functools.lru_cache(maxsize=8192)
def overhang(key):
    import file_archive_org_puzzles as fa
    return fa.under_overhang_cached(key) is not None


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    name = Path(rel).name
    return any(v.get("number") is not None and not v.get("skip") and overhang(f"{name}_{v['number']}")
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
