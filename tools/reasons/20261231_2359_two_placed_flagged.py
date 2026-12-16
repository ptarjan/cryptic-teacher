"""TWO_PLACED for flagged words (fa.band_readers two=True already reaches a flagged word's light: garbled_lines needs no tiling for it; read-time, no scan,
solution or key reads it).
Fault (12-16, 40 one-blank unfiled pages, stratified by paper; unfiled_rounds/nearmiss/measure.py): for 11 of the 40 the cached words of ch and en5
hold the blank light's own lines at one place, each closing on a count that fills it (9 with the same words); 5 of those 9 stood due under no
close-up reason, though their blank is a flag the close-up can vouch for (a capital inside a word "PhD,", a letter lost from a name "Esq.",
"MoD"), because each close-up reason's due() read the blank's flag or tiling by its own test and these pages were last read 11-15..12-01.
Rule: none new. The page is read again as GARBLED_LINE / BAND_ASK / TWO_PLACED read it (accepted only when the close-up equals an OCR reader
letter for letter, garbled_accept).
Due: a row read before REREAD, unfiled, whose verdict's blanks are 1-3 lights, each either "no reading laid a clue on it" or a flagged word a
close-up may vouch for (garbled_vouchable, GARBLED_CONTEXT, garbled_kind), where for EVERY blank the cached words of ch and en5 hold the light's
own lines at one place to a count that fills it, in the same words (two_placed.held same=True). No older specific reason holds it. Cached words only."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page left unfiled with 1-3 blank clues, a flagged word a close-up may vouch for or a light no reading laid, whose lines two page readers print at one place closing on a count that fits, its band read again as a close-up and taken when it equals a reader's words since"
REREAD = "2026-12-16T21:10:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def placed():
    spec = importlib.util.spec_from_file_location("reasons_two_placed_words", Path(__file__).with_name("20261231_2359_two_placed.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def askable(fa, why):
    """Whether blank reason `why` is one garbled_lines reads from a band: a lost light, or a flag the close-up reply may stand against."""
    why = str(why or "")
    return why.startswith(fa.LOST_WHY_REASON) or fa.garbled_vouchable(why) or fa.garbled_kind(why) \
        or any(why.endswith(f": {flag}") for flag in fa.GARBLED_CONTEXT)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    series = fa.paper_of(rel).series
    tp = ba = None
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if v.get("refused") or v.get("skip") or v.get("number") is None or not v.get("id") or not isinstance(blank, dict) \
                or not 1 <= len(blank) <= fa.LOST_LINE_MOST or not all(askable(fa, w) for w in blank.values()) \
                or fa.filed_state(series, v["number"]) is not None:
            continue
        tp = tp or placed()
        cells = tp.cells_of(v)
        if not cells or any(k not in cells for k in blank):
            continue
        ba = ba or tp.band_ask()
        if all(tp.held(rel, v["number"], int(k.split("-")[0]), k.split("-")[1], cells[k], ba, fa, same=True) for k in blank):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
