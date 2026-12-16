"""CLOSEUP_ACCEPT (fa.garbled_own, fa.numbers_held, fa.garbled_vouched's GARBLED_CONTEXT; read-time, no scan, solution or key reads it).
Fault (12-16, the close-up asks of the garbled path, 66 asks, 59 judged): a close-up reply that was a right reading stood refused where two
readings agreed on it. (1) garbled_own left a reply that opened on the light's number uncut, so the clue below it ("15 Nroht the skate (9). /
3 In fiction they went abroad (9)") ran into the body, and a lost count followed by the next clue's count (the same size) ran two clues
together. (2) garbled_accept refused every number before a word ("Blemish with 13 expression", "5 dn. of 13 ac."), a cross-reference, as a
neighbour's number run in. (3) A word with a digit in it ("IQ=150", "non-22dns", "P45s?") the reread and an OCR reader print alike between the
same words was refused as a flagged word.
Rule: the reply is cut at the clue's own count (a line opening on another clue's number ends the span first); a number before a word, and a
word with a digit in it, stand only when an OCR reader has the reply's words and no others (reader_equals) and holds the number or word between
the same neighbours; a shared head ("1 and 6", "13 & 14 What one means") stays refused. 24 of the 486 replies cached 12-02..12-16 are newly taken,
none wrong by eye.
Due: a row read before REREAD, not refused, whose blanks are 1-3 lights each a flagged word's or "no reading laid a clue on it" and at least one
a word with a digit in it ("a digit inside a word"), the clue unfiled. The cut class cannot be told from a ledger row; the page's own close-up
tells it."""
from fix_reasons import Reason

TEXT = "Page left unfiled with a clue blank as a word with a digit in it, the close-up reread of its line taken when an OCR reader prints the clue's words alike since"
REREAD = "2026-12-16T07:27:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
                or not any(str(w).endswith(": a digit inside a word") for w in blank.values()) \
                or fa.filed_state(series, v["number"]) is not None:
            continue
        return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
