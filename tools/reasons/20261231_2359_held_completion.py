"""HELD_COMPLETION (fa._answers_only for every paper's held puzzle; clue_solvable and clue_solved_reads without a crop).
Cause: answers_only, the Times's completion of a held puzzle's blank lights from its linked solution grid (the grid's
reading checked by checked_answers, the cell classifier's votes and the VLM's strips where the print is one it was trained
on, then the print's own crossings: printed_fit, clue_repeat, wordplay and definition), returned None for any paper outside
CELLS_CLASSIFIED / PRINT_CLASSIFIED, so the Financial Times, Independent and Sunday papers' held puzzles that the grid read
short stood short (stored verdicts of 2012-2026: 2,805 FT, 775 Independent, 1,042 Telegraph, 161 Sunday Times / Telegraph
and 303 Times full reads, none with an answers-only verdict).
Rule: the same steps for every paper; a step skips on what it lacks (no classified print: no crop, so no classifier or strip
step; the grid's reading, the held answers, the enumerations and the clues are the evidence).
Due: a row whose verdict is of a puzzle in tools/data/held_completion.json (stored data only: puzzles whose file had blank
lights on 12-06, a linked solution grid read, not refused, no answers-only verdict yet), read before the stamp; deferred to
any older specific fix reason. Answers only: the held clues stand (solution_fix).
The cell classifier reads these prints where its own letters agree with the accepted lights' (trove_solution_ocr.trusted,
fa.cells_trusted): a kept short reading is read again once (printed_stale, "trusted" mark), so a trusted grid gives the
classifier's crop to the steps and strips (asks kept to LATE_MAX lights a puzzle)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "held puzzle's blank lights, solution grid read short, completed from the print and its clues since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = Path(__file__).resolve().parent.parent / "data" / "held_completion.json"


def ids():
    if not hasattr(ids, "set"):
        ids.set = frozenset(json.loads(IDS.read_text()))
    return ids.set


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in ids() and v.get("solutionFrom") and not v.get("answersOnly") and not v.get("answersTried")
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=0, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
