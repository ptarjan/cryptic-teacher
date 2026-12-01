"""HANG_ANY (fa.hang_alts, _read_best_windows; read-time only, scan keys and solution_key 432a5818529a9b11 unchanged): a Gale page whose
window's left edge cut the hanging numbers off its first print column left every ACROSS clue of that column blank ("no reading laid a
clue on it", often "across clue [] names no light"). r344 cluster 2 (GaleTimes 1930-49, 182 rows): the multi-blank pages, a run of
consecutive ACROSS lights blank while the DOWN clues are laid (1947-05-16: 10 of 30 lights; 1944-03-10 9; 1940-10-23 11).
Cause (cached reader text, 1947-05-16 No 5360): the lead window [1158..2539] holds the clue columns; the first column's lines ALL start
at x 1160-1163, flush with the window's edge, none opening on a number, while the second column's numbers stand at 1462 over text at
1495 (the hang, 33 px). The numbers hang left of the first column's text, outside the window. FT_LEFT_HANG measured exactly this but
only for galeft, and only once a lead alternative had been read.
Rule (general, every Gale paper offered alternate windows, no year, weekday or paper gate): when the default read is poor, each cached
window of the page whose first print column shows no clue number while another column's numbers stand over their text (ft_hang: the
number-to-text distance of the numbered column, under half the pitch and under FT_HANG_LINES line heights) is read next as a "lead"
window with its left edge moved that far left, ahead of the other windows; kept only if crop_window.score is better, so a page that
files is untouched. The in-loop FT_LEFT_HANG step (a poor lead window read further left) now covers every such paper too.
Due: a Gale row of a paper in fa.ALT_WINDOW_PAPERS read before the cutoff, last verdict not refused, unfiled, with a blank ACROSS light
no reading laid a clue on, no specific fix due, whose cached windows give a hang."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page with its first clue column's hanging numbers cut off by the window's left edge, read with the edge moved left since, for every Gale paper"
REREAD = "2026-12-01T16:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.paper_of(Path(rel)).key not in fa.ALT_WINDOW_PAPERS or fa.specific_fix_reason(row):
        return False
    d = type("D", (), {"name": rel.split("/")[-1]})
    for v in row.get("verdicts") or ():
        blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
        if v.get("refused") or v.get("skip") or not v.get("unfiled") \
                or not any(k.endswith("-across") and "no reading laid" in str(w) for k, w in blank.items()):
            continue
        if fa.hang_alts(d, v):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
