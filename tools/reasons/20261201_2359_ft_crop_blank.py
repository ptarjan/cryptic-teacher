"""FT_CROP_BLANK (fa.crop_laid, read-time in read_page after the VLM steps; scan boxes and keys unchanged): a Gale FT page whose
blank light's clue line every reader found and numbered but read as punctuation (r334: 197 Gale FT rows, mostly 1-3 DOWN lights
"no reading laid a clue on it", 2000-09 and 1980-89; 2003-09-20's 18 down, ". ." from ch and en5, "" from the third, the page's
other dot-only lines laid from a better reading). lay_loose and build see no words in such a reading, so no reading laid the light.
Rule (general, measured on the page): on a print whose laid clues mostly carry counts, a light still blank after every other step
has its clue lines (ocr_retry.clue_lines, the readers' own boxes) cropped and read again by Tesseract at several scales and
binarisations (ocr_retry.read_line); a line is taken when two variants print it alike; the clue is laid only when its text has
words, ends in a count that fills the light and passes ocr_clues.unfit. Only blank lights are touched.
Due: a Gale FT row read before the cutoff with a light "no reading laid a clue on it" and no older specific reason."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page with a clue line the readers numbered but read as punctuation, its crop read again since"
REREAD = "2026-11-30T19:35:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleFT(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(not v.get("complete") and any("no reading laid a clue on it" in str(why)
                                             for why in (v.get("blank") or {}).values())
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
