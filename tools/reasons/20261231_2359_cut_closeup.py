"""CUT_CLOSEUP (fa.cut_closeups / fa.cut_mended, mend_garbled_clues.cut_clues / light_listing; read-time, no scan, solution or key reads it).
Fault: a filed clue that lost its last words ("European on top of" for "European on top of the world") sits in the corpus because only one
page reader holds the whole clue closed by the light's count, and mend_garbled_clues wants two. Rule: while a page is read, a filed clue
that is a shorter run of the words of ONE reader's whole clue (the extra words real words; the whole mend, tried with a close-up that
spells the reader's words, would be made) gets one close-up of its band (BAND_ASK's, as wide as the print column), and the reply stands
as the second reading only when its words are the reader's letter for letter; decide() then mends the held file as mend_garbled_clues
does (set_clue_text, a source_clue_wrong row opening "Page readings: ", an annotated clue queued for its redo). A clue a
source_clue_wrong or setter_error row names is left alone. No page is read again for this: it rides on the reads the queue makes.
Due (this reason only): the pages of EDITIONS, the filed pages whose cached readers already hold a clue so (the test clues of 12-15:
Independent 3153 and 523), read before REREAD."""
from fix_reasons import Reason

TEXT = "Filed page whose clue is cut short of a page reader's whole clue, a close-up of its band asked as the second reading since"
REREAD = "2026-12-15T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
EDITIONS = frozenset({"GaleIndependent1996UKEnglish/1996-11-25", "GaleIndependent1988UKEnglish/1988-06-14"})


def due(row):
    import file_archive_org_puzzles as fa
    return bool(row and "inputs" in row and row.get("edition") in EDITIONS and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
