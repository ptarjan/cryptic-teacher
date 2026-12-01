"""RESPACE_FLAGGED (fa.respace_flagged, read-time in the ungluing re-read; r339 cluster "blanks(1): '..': a stray mark inside a word /
a digit inside a word / not a word", Gale Sunday Telegraph 56 rows, Gale Times 22, others).
Shape: the one blank light's token is a reader's words run together over a mark ("land:a", "least),oneof", "sleep!it", "of1",
"mostof"); another reader prints the same letters apart and clean ("land: a", "least), one of"), yet the lead's line won the vote and
the clean pair (en5, times) was never taken for it.
Rule (paper-agnostic, no year gate): after a default read leaving a light blank, the page is read again with each reader's token that
ocr_clues.suspect() flags put as another reader prints the same letters and figures in the same order (a run of 2-8 of its tokens that
suspect() passes, with a neighbouring word of the clue equal on one side, both for a short token); only gaps and marks come from the other
reader, the letters are its own. Kept only if crop_window.score reads better, so a filed page cannot read worse.
Outside ocr_clues.py/clue_text.py: scan keys and solution_key unchanged (check r180 keys2.py vs HEAD~1).
Not mended (left for later): FT single letters every reader prints ("x" in "4 x 100", "o" for the vocative "O"), 'Try t get' where all
readers share a dropped letter: that needs a crop re-OCR of the clue line, not a text vote.
Due: a Gale row read before the cutoff, not refused, with one or two blank lights, one of them a token suspect() flags as a stray
mark / digit inside a word or not a word, that no older, specific reason makes due."""
import re

from fix_reasons import Reason

TEXT = "Gale page with a light blank for a word run into the next over a mark, read since with the clean reader's word gaps"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
WHY = re.compile(r"'.+': (?:a stray mark inside a word|a digit inside a word|not a word)$", re.S)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if isinstance(blank, dict) and 1 <= len(blank) <= 2 and not v.get("refused") \
                and any(WHY.match(str(w)) for w in blank.values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
