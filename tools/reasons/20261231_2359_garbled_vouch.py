"""GARBLED_VOUCH (fa.garbled_vouched, fa.garbled_own and fa.garbled_readers in fa.garbled_accept; read-time, outside scan(): scan keys and
solution_key unchanged, checked with keys2.py on master and this tree).
Fault: GARBLED_LINE's reread (a clue's own line band, read again by Tesseract and the VLM) was refused whole when any word of it was one
suspect() flags, however well the readers agreed on it: ocr_clues.held(body, []) fails every flagged word, since no reading is given to
mend it from. The cached VLM replies of the garbled-line asks (vlm_reader replies, ids from vlm_asks.log) of the 39 pages that were
asked and still blank: 21 refused there (held), 14 not opening on the light's number or not closing on its count (the band took a
neighbour's lines), 6 flagged repeated words and names; names, dialect and foreign words (Murat, clamb, wur, douloureux, MySpace?) and
a repeated word the setter prints (a Greek letter to a Greek show place) among them.
Rule (any paper): the reread is cut to the clue's own lines (from the line on its number to the first line closing on a count that fills
the light); a word it flags as not a word, a name, a name's letter, an apostrophe, a capital inside, or a repeated word stands when an
OCR reader's own lines for the clue spell it letter for letter as often as the reread does (the VLM's blind reading and the OCR reader
are two readers) and is kept as the clue's asPrinted. A stray mark, a digit and a lone letter are never vouched (a letter-spaced word is
respaced, not taken as printed). Every other gate stays: the number, the count, no other flag, like the readers' line.
Due: a row read before the cutoff, no older specific reason, with an unfiled numbered verdict whose 1-3 blanks are all garbled_blank
and one flags a word GARBLED_VOUCH names (fa.garbled_vouchable)."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "page left blank with only clues the readers printed flawed, one flagged word a name, dialect or repeated word an OCR reader and the clue's band read again spell alike, read again from the clue's own line band"
REREAD = "2026-12-15T10:57:00+00:00"  # placeholder: the lander stamps the push time (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    spec = importlib.util.spec_from_file_location("garbled_line_reason", Path(__file__).with_name("20261225_2359_garbled_line.py"))
    shape = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shape)  # GARBLED_LINE's own verdict test: numbered, 1-3 blanks, all garbled_blank
    series = fa.filing_series(fa.paper_of(Path(rel)))
    for v in row.get("verdicts") or ():
        if not shape.garbled_verdict(v, fa.garbled_blank) or fa.filed_state(series, v.get("number")) is not None:
            continue
        if any(fa.garbled_vouchable(why) for why in v["blank"].values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
