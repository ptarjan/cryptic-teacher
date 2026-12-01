"""MISFIT_ALONE (read-time only; lay_loose's second pass, scan keys and solution_key 432a5818529a9b11 unchanged): a clue laid by its
number only when one of its counts fills the light the number names. A clue whose number was misread (24 read 14, so it names a light
the other "14" fills, or one of another length) was left unlaid, and the light it belongs to stayed "no reading laid a clue on it".
r342 (GaleTimes 1930-49, 247 open of 413 blank rows; 155 of the 247 read "N-across: the enumeration reads as ['8'], the grid holds 10
letters" beside a light with no clue, 70 of them a single blank light; the rows are not worse than their earlier reads: of the 191
rows newly counted, 153 had the same blank count at their last two reads, 27 fewer, 11 more).
Rule (general, read-time): the second pass NUMBERLESS_FIT (every Gale daily and Sunday cryptic paper, fa.ALT_WINDOW_PAPERS) takes a
numberless clue to the one free light its count alone fills, no other free light of that length, no other clue wanting it, a clue
opened by a capital. A clue whose number names no free light, or names one no count of the clue fills, is read the same way: its
number is the unreliable part, its count and words are not. Only lights no reading laid by number are free, so no clue already laid
is moved; a page whose other readings lay more keeps them.
Due: a Gale row read before the cutoff whose last verdict is not refused, still unfiled, holds a light no reading laid a clue on beside
an enumeration the grid's light does not fill, no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page unfiled with a light no reading laid a clue on beside a clue whose count its light does not fill, the clue laid on the one free light its count fills since, for every Gale paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
    return "the enumeration reads as" in str(v.get("imageDisagrees") or "") \
        and any("no reading laid a clue" in str(w) for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
