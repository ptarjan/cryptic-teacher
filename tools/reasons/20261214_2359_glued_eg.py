"""GLUED_EG (write-time only; scan keys and solution_key 432a5818529a9b11 unchanged: punctuation.py is no scan's code): the
write gate refused a clue "holds a stop glued to the next word" for "withe.g.", "frome.g.", "Artiste.g.", "thati.e.": the print
sets "e.g." / "i.e." after a thin space every reader loses, so the abbreviation ran into the word before it, and the mend only
split a stop between two listed words ("withe" and "g" are neither). r347 census: 17 Gale pages (Independent 13, FT 3, Telegraph 1)
refused only so, none ever filed (a reread prints the same run-on).
Rule (general, every paper's clue text, punctuation._edits): a word ending in the letter before an abbreviation's first stop
(LOST_SPACE_ABBR: "e" before "g", "i" before "e") whose remainder is a listed word of two or more letters takes a space before that
last letter ("withe.g." -> "with e.g."); a remainder that is no word ("Ile.g.") stays refused.
Due: a Gale row of any paper read before the cutoff with a verdict whose write the gate refused only over clues' punctuation each of
which the mends now clear (fa.punct_clean), its puzzle not held whole, no specific fix due."""

from fix_reasons import Reason

TEXT = "Gale page whose write the gate refused over a clue's punctuation (an abbreviation run into its word, \"withe.g.\") that the mends now clear, for every Gale paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        if not v.get("id") or not fa.punct_clean(v.get("refusedWrite")):
            continue
        if not (fa.filed_state(v["id"].rsplit("-", 1)[0], v.get("number")) or (False, False))[1]:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
