"""CENTRED_WORDS (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): a light blank "starts mid-clue" whose head
number or head line the column window's edge cut: columns() takes a word for the window holding its left edge and drops one whose
right edge passes the window's, so a clue's number standing a few pixels left of its gutter (Gale Independent 1999-12-07's "6" at
x 903 of a gutter at 906, the others' at 908-911) fell to the column beside, ended past that window's right edge and was dropped
there too: the clue read from its words alone, headless, and a lower-case start (or the clue before's tail) left it "starts mid-clue".
r344 (GaleIndependent 1995-2004, 38 rows blank in one light "starts mid-clue"): in the cached RapidOCR reads (ch and en5 alike)
the head number was present as its own box in 13 rows, glued to its line in 17, both in 5, and absent from every read window in 6.
Rule (general, read-time, any Gale paper of fa.ALT_WINDOW_PAPERS): once the default read is poor and a clue window's words include
one whose centre stands in a window but whose box overhangs the window's left or right edge by at most the median line height of
the page's lines (fa.centred_lines), the same window is read again with those boxes cut to the window's edges (alt "centred"); it
is kept only when _read_best scores it better than the default read, so no filed page can read worse.
Due: a Gale row of a paper in fa.ALT_WINDOW_PAPERS read before the cutoff whose last verdict is not refused, still unfiled, with 1-3
blank lights, one of them "starts mid-clue", no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with a light blank starts mid-clue, its words read again by the column holding their centre, for every Gale paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MOST = 3


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.paper_of(Path(rel)).key not in fa.ALT_WINDOW_PAPERS or fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    return 0 < len(blank) <= MOST and "starts mid-clue" in blank.values()


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
