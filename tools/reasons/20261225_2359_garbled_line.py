"""GARBLED_LINE (read-time, every paper; file_archive_org_puzzles.garbled_lines): a page whose only blanks are clues one flagged word
blocks ("'bk': not a word", "both read 'bk', not a word", "'l0ve': a digit inside a word", "'ab': a stray letter", "'Mc': a letter
lost from a name", "a word misread as a name", "a capital inside a word") was left unfiled because every reader printed that word
garbled, so no vote or held-word rule could mend it. r359 one-blank tally of that shape: Gale Times 22 stray letter + 15 not a word
+ 7 stray mark + 5 capital + 5 word-as-name + 3 name letter + 2 digit; Gale Telegraph 11 name letter + 7 word-as-name + 7 earlier
word repeated; Independent 7 capital + 5 digit + 4 name + 3 repeated + 3 name letter + 2 not a word; SunTel 4 digit + 4 "both read" +
3 stray mark; FT, Guardian, TLS, Sunday Times and others 1-5 each.
Rule (a layout-free read, any paper whose page has its clue columns' lines): when every blank of the page is such a clue (at most
three), the clue's own line band (its number's line to its count, in the reader's column) is read again by the Tesseract variants and,
if those give nothing usable and the VLM is up, by a VLM crop of that band; the new text is kept only if it leads with the light's
number, closes on a count that fills the light, passes unfit_held (no flagged word) and reads like the line the readers printed
(AGREE_SIMILAR). A filed page cannot read worse: a refused reread leaves the blank as it was.
Due: a row read before the cutoff, no specific fix due, with an unfiled verdict (a number, not skipped for another reason than a blank
clue) whose blanks are all of that shape, at most three."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page left blank (clue blank, not filed) with only clues one flagged word blocks (not a word, stray letter, digit, name), read again from the clue's own line band (OCR variants, then a VLM crop), for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MOST = 3
BLANK_SKIP = "a clue is blank"


def garbled_verdict(v, shaped):
    """Whether verdict `v` is a numbered page whose blanks are all of the flagged-word shape (`shaped(why)`), 1..MOST of them, its skip
    (if any) only the blank clue's."""
    skip = v.get("skip")
    blank = v.get("blank") or {}
    if v.get("number") is None or (skip and not str(skip).startswith(BLANK_SKIP)):
        return False
    return 0 < len(blank) <= MOST and all(shaped(why) for why in blank.values())


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    series = fa.filing_series(fa.paper_of(Path(rel)))
    return any(garbled_verdict(v, fa.garbled_blank) and fa.filed_state(series, v.get("number")) is None
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
