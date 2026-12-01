"""RESPACED (read-time, ocr_clues.unstrayed; solution_key 432a5818529a9b11 unchanged, scan keys expected unchanged: unstrayed is clue
reading, not title/solution scanning): a clue blanked "'x': a stray letter" where the letter is a piece of a word a reader spaced apart.
r348 census: GaleTimes stray-letter blanks 1 -> 22 open. Not a regression: HELD_STRAYS (16:00 UTC) and GLUED_EG re-dued them, the
rows were read again 17:13-17:38 UTC (all 22 wrote the same blank letter in October's reads) and now count open instead of planned.
HELD_STRAYS cannot clear them: the corpus shows the letters are the VLM's spacing ("the coo l ___" for a print "cool", Times 1964-11-16;
"T r i m t w o - striper" for the print's "Trim tWo-striper", 1956-01-07, blank 'm' one read and 'r' the next), the OCR readers' differing
neighbours or edge position (a letter at a clue's end: "winners are q"), so no two readings print the letter between the same words.
Rule (general, every paper's clue text): a stray letter lying in a stretch of up to RESPACED_WIDEST tokens that, closed up (letters and
digits in order, case and marks ignored), are the same characters as a run of fewer tokens a reading prints between the same neighbours
(or both at the clue's edge), holding no stray letter itself, is that reading's run: the clue takes its spacing, no letter guessed.
Due: a Gale row of any paper read before the cutoff whose last verdict is unfiled with 1-3 blanks one of which is a stray letter,
no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale page unfiled with a clue blank as a stray letter that is a word's piece a reader spaced apart, closed up where a reading prints the letters, for every paper"
REREAD = "2026-12-01T21:16:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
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
