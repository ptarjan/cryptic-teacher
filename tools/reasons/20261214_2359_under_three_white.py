"""UNDER_THREE_WHITE (fa.under_three, fa.crossing_words; read-time, no scan key moves).
Fault (independent-326, Gale 1987-10-24; 11 of its 32 clues cut short, run into a neighbour's or carrying a neighbour's words: 1 down
"Leaders of ground radar have ment", 2 down "Belt bars", 3 down "... it's not fashionable again? Churchman's fantastic!", 15 across "Fancy
vehicle for group perts"): under_three() cuts the windows under the grid at the left edges of three evenly pitched columns of clue-number
starts. Here the third "column" was the letters of the "Yesterday's solution" box under the lists, read as digits (8 starts at x 406, the
word-level reading's 1, 0, 3, 4 in the grid's cells): the pitch 195 / 406 / 574 was even, so the windows were cut at x 402 and 569, THROUGH the
ACROSS list (x 193-540). Its lines were halved between two windows and the DOWN list's rows were laid with the print's other column.
cached words: under_three over the ch and word-level readings gave (402, 569, 955) for a gutter at 559; nothing crossed the gutter, 16 lines
crossed the cut at 402.
Rule (any paper, no year gate): a cut under_three() sets is a gutter, so no more than twice the words plus one may cross it than cross the gutter under_gutter() found
(crossing_words, the same count under_gutter's UNDER_CROSSING compares); a cut a column of clue lines runs through leaves the two windows as they
were. Pages whose columns are really three have white cuts, so they read as before.
Due: a row read before REREAD, one of whose verdicts is a puzzle of tools/data/under_three_white_puzzles.json: the filed puzzles whose cached
words (rapid/<date>_<number>.{ch,en5,times}.json) give a different three-window cut with the rule than without. No specific fix due."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Independent page whose clue windows were cut through a clue column by number-like starts that were no clue numbers, read again with white cuts only"
REREAD = "2026-12-14T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
PUZZLES = Path(__file__).resolve().parent.parent / "data" / "under_three_white_puzzles.json"


def puzzles():
    if not hasattr(puzzles, "set"):
        puzzles.set = frozenset(json.loads(PUZZLES.read_text(encoding="utf-8")))
    return puzzles.set


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
