"""GLUED_WORD (file_trove_puzzles.glued_word, any paper; read-time only, no scan, solution or key moves).
Cause (Telegraph first reads left incomplete, ledger rows 12-10): a reader's whole list is lost where the text stops "cannot find a
clue number" at a clue number run into a first word the parser did not split: a first-person contraction ("1I'm", the ch reader on
1968-09-03: its DOWN list lost, the page's other reader holding no second vote on six across clues) or a word of one or two letters
("5to a", "17A man"). clue_text.glued_number takes only a word of 3 letters or more. Over the whole ledger the rule takes the stop
text of 11 blank and 2 refused Telegraph pages, 5 Sunday Telegraph, and about 25 blank or refused pages of the Times, FT, Independent and
Guardian; 62 filed Telegraph pages lost a reader to it and filed on the other.
Rule (general, the stop text's own shape): where nothing else takes the text at a list's clue position, a number the list's own order
allows (clue_text.glued_number's `prev` rule), run into a contraction or a 1-2 letter word that a lower-case word follows, is a clue
number and the word stays the clue's first word. Only a position the list would stop at, so a list that parses parses as it did.
Due (ledger row only, no file opened): a row read before the stamp with a verdict not filed whole (refused, blank or unfiled lights)
whose unparsed text is a stop the rule now takes."""
import re

from fix_reasons import Reason

TEXT = "page whose reader's list stopped at a clue number run into a short first word or a contraction, split since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
STOP = re.compile(r"cannot find a clue number at: (['\"])(.*)")


def stopped_at_glued_word(row):
    """Whether a verdict of ledger `row` that is not filed whole has a reading unparsed at text GLUED_WORD takes."""
    import file_trove_puzzles as ft
    for v in (row or {}).get("verdicts") or ():
        if not isinstance(v, dict) or not (v.get("refused") or v.get("blank") or v.get("unfiled")):
            continue
        for text in (v.get("unparsed") or {}).values():
            m = STOP.search(str(text))
            if m and ft.glued_word(m.group(2), 0):
                return True
    return False


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return stopped_at_glued_word(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
