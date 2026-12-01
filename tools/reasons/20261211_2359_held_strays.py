"""STRAY_HELD (read-time; scan keys and solution_key 432a5818529a9b11 unchanged): a clue blanked "'x': a stray letter" though every
reading that has it prints that letter between the same two words. ocr_clues.strays flags every lone small letter outside
LONE_LETTER_OK, LETTER_PAIRS and NAMES_LETTER; its verdict read none of the readings, so a letter the print holds (a setter's "x",
a lettered part "(b)", an initial "e.", a letter a clue names) refused the page as a reader's speck does.
r344 census: 125 rows blank for a stray letter, 102 of them Gale (Telegraph 32, FT 26, Indy 18, Sunday Telegraph 15, Times 21,
Sunday Times 8, TLS 1); letters x (14), s, t, n, e, r, d, bracketed (b) (m) (o) and stopped e. n. p. d. among them.
Rule (general, any paper): a stray letter strictly inside the clue (a speck stands at its edge: a column rule, a margin mark) that
every reading holding the clue (two at least) prints as the same token (same stop or bracket on it) between the same two words is
the print's own: fa.held_strays puts it in the clue's asPrinted (shared_printed at the vote, tail() after the VLM's pick), and
fa.unfit_held lets unfit_blanked pass it; edition_commit.strayed skips a letter asPrinted holds, so the filed clue is not due again.
Any other flag in the clue, its count and bleeding still refuse it.
Due: a Gale row read before the cutoff whose last verdict is unfiled with 1-3 blanks, one of them a stray letter, no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale page unfiled with a clue blank as a stray letter that every reading prints between the same words, held as printed, for every paper"
REREAD = "2026-12-01T16:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MOST = 3


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    return 0 < len(blank) <= MOST and any(str(w).endswith(": a stray letter") for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
