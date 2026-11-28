"""MID_NUMBERLESS (fa.mid_other, any paper): a page unfiled with one light blank "starts mid-clue" whose head another reading
printed with the clue's number lost (r320 cluster: 53 Gale Independent rows, 1999-09-23's 24 across the first).
Shape: one reader prints "23 Struck camp (8)" then "told (6)" with no number (the head line "Bring out criminal when" lost),
another prints "Bring out criminal when told" with its number lost and, its count lost too, the clue after it run on
("... told American volume with a binding ..."). Neither reading numbers the clue, so mid_other(), which wants a whole clue
under the light's own number, found nothing, and was only run for three papers.
Rule (shared reader code, no paper gate, no fixed px): mid_other() runs for every paper; for a light blank "starts mid-clue"
it also takes as the whole clue the one clue no reading numbers whose words end in the tail the readings print for the light
(a lower-case clue under its number, or a numberless one whose count fills the light), cut off the clue after it when a
reading ran that on; the existing vote (reconcile, the tail's words borne out by the other readings, fill count) judges it.
Due: a row with a verdict not complete, unfiled, a light blank "starts mid-clue", read before the cutoff."""
from fix_reasons import Reason

TEXT = "page with a clue blank 'starts mid-clue' whose head a reading printed with its number lost, laid from it since"
REREAD = "2026-11-28T20:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}):
        return False
    if not any(not v.get("complete") and not v.get("refused") and v.get("unfiled")
               and "starts mid-clue" in (v.get("blank") or {}).values() and len(v.get("blank") or {}) <= 3
               for v in row.get("verdicts") or ()):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
