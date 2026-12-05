"""SPACED_NAMES (ocr_clues.spaced_spelt / name_derived; a letter-spaced proper adjective closes up).
Fault (times-1649 5-down, the print: "T e n n y s o n i a n ephemerae (7)"): the Times set a word of emphasis letter-spaced and
spaced_runs closes it up only when its letters spell a lexicon word. "Tennysonian" is no lexicon word, so each of its letters
stayed a lone small letter, strays() blanked the clue ("'e': a stray letter") and the puzzle stayed unfiled on that one clue.
Rule (any paper, no year gate): a capitalised letter-spaced word (a capital first, the rest lower case: spaced capitals are a
solution grid's letters spilt into the clue) that the lexicon lacks closes up when the corpus knows it whole (ocr_clues.known:
"Shakespearean", "Dickensian") or it is a name or word known to the lexicon or the corpus's clues, four letters or more (its
lost final e/a/y put back: "Georg(e)ian"), plus an ending of NAME_ENDINGS (ian, ean, an, ic, esque, ite). A speck in the stem or the
ending ("Tennysonxian") fails both, and the existing guards (SPACED_LETTERS lone letters, a word spelt two ways, a closed-up pair)
stand.
Due: a row of any paper read before the cutoff whose last verdict wrote a puzzle unfiled with a blank clue that is a lone small
letter (fa.spaced_unfiled), its puzzle not held with every clue, no specific fix due; once each."""
from fix_reasons import Reason

TEXT = "page unfiled with a clue blank as a stray letter, a capitalised letter-spaced name or proper adjective now closed up (Tennysonian), for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return fa.spaced_unfiled(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
