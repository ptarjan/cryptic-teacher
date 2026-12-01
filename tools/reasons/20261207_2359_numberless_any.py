"""NUMBERLESS_ANY (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): lay_loose's second pass `fits_alone`
(a clue whose number was lost takes the one free light in its direction whose length its count alone fills, no other free light of
that length, no other numberless clue wanting it, a capital-opened clue only) served only the Gale Times pages of 1930-39
(fa.numberless_fit_on). r341 cluster 3 (GaleTimes 1940-49, "no reading laid a clue on it", 117 rows, 1-3 lights each; 95 of them
read "across clue [] names no light the grid numbers after N (the next is M-across)": the clue is there, its number is not) is the
same shape; the rows were not worse than their earlier reads (blank counts unchanged between the reads), they were newly counted.
Rule (general, read-time): the second pass reads only the clues' own counts and the grid's lights, so it is offered to every Gale
daily and Sunday cryptic paper (fa.ALT_WINDOW_PAPERS) and every year. It lays a clue only where exactly one light fits, so it
cannot move a clue already laid by number, and a page whose other readings lay more keeps them (loose is built from every reading).
Due: a Gale row read before the cutoff whose last verdict is not refused, still unfiled, holds a clue "[]" naming no light or a
light no reading laid a clue on, no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with a numberless clue or a light no reading laid a clue on, the clue laid on the one light its count fills since, for every Gale paper"
REREAD = "2026-12-01T11:38:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
    return "clue [] names no light" in str(v.get("imageDisagrees") or "") \
        and any("no reading laid a clue" in str(w) for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
