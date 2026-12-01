"""GLUED_SPLIT (fa.split_glued, read-time; r337 Gale Sunday Telegraph clusters "blanks(4+): no reading laid a clue on it" 55 rows and
"blanks(4+): no other reading has '..'" 45 rows, mostly 1960-64 and 1980-84).
Tally of the 101 open rows' blank lights by what the cached readers print for the light (a reader's line carrying its count):
a reader's line of 13+ letters run together ("Leadleddranatcallytoone'smarriase(7)", "24AyoungsowlostinCamobejhown(3)") 150 of
~360 lights, several readers' lines for the light 136 (a vote that failed on words), no line at all 25, one reader's line 47.
A reader that runs words together gets no vote partner: vote()/unglued() part only an exact or one-misread run of the lead's words,
and a run of 8+ letters with several misreads ("Baskimmoiseless on(he snow", for "Basking noiseless on the snow") pairs with nothing.
Of 573 glued lines in 41 cached pages 402 have another reader's line 0.85 or more alike by letters, and that line's word breaks
are the print's.
General rule (paper-agnostic, no year gate): after a default read that leaves a light blank, the page is read again with each
reader's glued words (a letter run of 12+ that is no word) parted at the word breaks of the best-like line of another reader
(difflib ratio of the letters >= 0.85, breaks mapped through the aligned blocks, a space only inside a glued run), and that read is
kept only if it scores better (crop_window.score: more lights filled, fewer blank), so a filed page cannot read worse.
Outside ocr_clues.py and clue_text.py: scan keys and solution_key (432a5818529a9b11) unchanged (r180 keys2.py, same output as HEAD~1).
Offline (59 puzzles of 41 rows, the page read before and after): 572 blank lights to 480, 26 pages better, 0 worse (kept only if better).
Due: a Gale Sunday Telegraph row read before the cutoff whose last verdict is not refused and has four or more blank lights, one
"no reading laid a clue on it" or "no other reading has ...", that no older, specific reason makes due."""
from fix_reasons import Reason

TEXT = "Gale Sunday Telegraph page with lights blank for a reader's glued words, parted at another reader's word breaks and read since"
REREAD = "2026-12-01T02:12:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleSundayTelegraph") or "inputs" not in row or not row.get("verdicts"):
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row["verdicts"]:
        blank = v.get("blank")
        if not isinstance(blank, dict) or v.get("refused") or len(blank) < 4:
            continue
        if any(str(why).startswith(("no reading laid a clue", "no other reading has")) for why in blank.values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
