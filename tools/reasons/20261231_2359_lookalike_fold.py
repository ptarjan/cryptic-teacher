"""LOOKALIKE_FOLD (fa.reader_equals, fa.context_alike, fa.words_alike; garbled_ends_alike's line-break join; read-time, no scan, solution
or key reads it).
Fault (12-16, the close-up asks of the garbled path): a close-up reply was refused where it differed from every OCR reader only in the print's
lookalikes, though two readings agreed on the clue. reader_equals and context_alike (a number before a word, a word with a digit in it, the
BAND_ASK `exact` rule) compared the letters and digits as they stood: the reply's multiplication sign against a reader's x ("3ft x 2ft",
times-16636's 13 down, its only blank), 1/I/l and 0/O where a reader slipped ("Iay down", "2l across", "g0 gay"). And garbled_ends_alike,
which takes a reply with no count when two readers' lines end as it does, took the reader's "Con- fucianist" (a word broken at a line's end) for
two words against the reply's one (telegraph-13029's 6 down).
Rule: a reply and a reader are alike when their words are equal once the multiplication sign is x, 1/I/l are one letter and 0 is O (words_alike);
the text kept is always the reply's. A reply's own 1 or 0 folds only in a token of figures alone ("21", "104", "1 across"): in a token with
letters ("E11", "M1", "1S", "1st") it is the digit inside a word that must be printed alike, not a reader's letter, and stays exact. A reader's
line-break hyphen ("Con- fucianist") is tried joined as well as as it stands. No paper, year or threshold gates either.
Measured on the VLM corpus (474,936 distinct rows): 6,091 become equal only after the fold (6,160 before the digit-in-a-word narrowing; the 69 it
drops are mostly right replies, "M1", "1st", kept as exact-print only); 40 sampled, none wrong by eye.
Due: a row read before REREAD, unfiled, whose 1-3 blanks are each a flagged word's or "no reading laid a clue on it" and at least one a word with
a digit in it ("a digit inside a word"): the clue a close-up reply can have been refused for. A "not a word" blank is not made due (the line-break join
cannot be told from a ledger row).""" 
from fix_reasons import Reason

TEXT = "Page left unfiled with a clue blank as a word with a digit in it, the close-up reread of its line taken when it differs from an OCR reader only in lookalike characters (x and the multiplication sign, 1/I/l, 0/O) since"
REREAD = "2026-12-16T13:20:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
FLAGS = (": a digit inside a word",)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    series = fa.paper_of(rel).series
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if v.get("refused") or v.get("skip") or v.get("number") is None or not isinstance(blank, dict) or not 1 <= len(blank) <= fa.LOST_LINE_MOST \
                or not all(fa.garbled_blank(w) or str(w).startswith(fa.LOST_WHY_REASON) for w in blank.values()) \
                or not any(str(w).endswith(FLAGS) for w in blank.values()) \
                or fa.filed_state(series, v["number"]) is not None:
            continue
        return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
