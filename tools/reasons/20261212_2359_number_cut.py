"""NUMBER_CUT (read-time, fa.clue_number_mended in unfit_blanked; scan keys and solution_key 432a5818529a9b11 unchanged): a clue refused
"holds a clue number and text: '..'" (ocr_clues.bled / clue_text.NUMBERED_IN) that the grid's count can mend.
r345 census: 91 rows (Gale Independent 37, Telegraph 18, FT 9, Sunday Telegraph 7, Times 7, Independent Sunday 6, Guardian 4, Sunday
Times 2, FT archive 1), mostly one blank light. Verdict texts: the number is the light's own in 13 of the first 90 ("6 Bad-
tempered B" in 6-down, "9 They have the" in 9-down, "23 Less restraine" in 23-down: the print's number read into the clue), the rest
another clue's number, a lower or higher light's, standing in the clue's text. The vote's run-on cut (reconcile) only takes a number
above the clue's own that names one of the next two lights, and own_number_dropped only the first token of the primary reading, so
the voted clue kept both and unfit_blanked refused it.
Rule (general, any paper, no year gate): the clue's count fixes which side of a number is its own. (a) The text opens on the light's
own number: dropped. (b) Another clue's number inside, the head ending in a count that fills the light: head is the clue. (c) Another
number opens the text, what follows ending in a count that fills the light: dropped. Taken only when the mended clue passes
unfit_held() and holds no clue number; else the clue stays blank as before, so no filed page changes.
Due: a row read before the cutoff, last verdict unfiled, 1-3 blank clues one of them holding a clue number and text, no specific fix."""
from fix_reasons import Reason

TEXT = "page unfiled with a clue refused for a clue number inside it, cut at its count or at the light's own number, for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MOST = 3


def due(row):
    import file_archive_org_puzzles as fa
    row = row or {}
    if "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    return 0 < len(blank) <= MOST and any(str(w).startswith("holds a clue number and text") for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
