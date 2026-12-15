"""SUDOKU_TEXT (ocr_clues.sudoku_text, refused by ocr_clues.fault so every reader's unfit() blanks it; corrects() takes any clean reread over a held one; scan keys unmoved).
Fault (ftcryptic-13031 23 down CASTE, -13084 25 down NEE, -12890 23 down OWNER, -13386 23 down MUFTI): the Financial Times page prints a sudoku beside the last
down clue, and the reader joined the sudoku's digit columns to that light and filed "6 1 3 4 8 6 3 2 5 7 86 7 9 ..." as its clue.
Rule (any paper, any year): a text of at least a row's width (9) of separate digit groups and no word is a sudoku, never a clue; the light stays blank
at filing, and a held clue like it counts as damaged (faults(), so keep_held_clues drops the held text; corrects(), so corrected_clues takes the reread's).
Due: a row whose verdict is a puzzle of tools/data/sudoku_text_puzzles.json, read before the cutoff; no specific fix due. It ends when the row is read again."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Financial Times page whose last down clue was filed as the digits of the sudoku printed beside it, read again"
REREAD = "2026-12-15T04:32:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
DATA = Path(__file__).resolve().parent.parent / "data" / "sudoku_text_puzzles.json"


def puzzles():
    if not hasattr(puzzles, "got"):
        puzzles.got = frozenset(json.loads(DATA.read_text(encoding="utf-8")))
    return puzzles.got


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
