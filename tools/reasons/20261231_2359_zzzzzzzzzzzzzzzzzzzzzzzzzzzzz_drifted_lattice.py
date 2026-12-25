"""DRIFTED_LATTICE (trove_solution_ocr.filled on a solution reading that left lights blank).
Cause (12-24): a sharp solution picture read few lights because every lattice it was read on sat 0.2-0.5 cell off the
grid, which block_agreement (cell middles) scores 1.0, so letters were cut in half (telegraph-14345: 8 of 32 lights, 31
on the lattice fitted to whole cells).
The reader's own reading stands; the lattice fitted to whole cells fills only the lights it leaves blank.
Due: a row with a short or refused reading of a puzzle in tools/data/drifted_lattice_puzzles.json whose filed file has a
light with no answer, read before REREAD. A puzzle with every light answered has nothing this can fill, and an unfiled one
is not asked.
The list: the puzzles with a saved solution picture, not made whole by the answers typed off the pictures on 12-24, on whose
picture the fitted lattice is added; no lattice is stored in the ledger. None is left out for its print: the cell
classifier's sure share does not tell which will be read whole."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "solution grid read on a lattice off its blocks, read on the fitted one since"
REREAD = "2026-12-25T18:00:00+00:00"  # ahead on purpose, the lander's placeholder: it stamps the push minute (UTC)
PUZZLES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "drifted_lattice_puzzles.json").read_text()))


def short(verdict):
    """Whether a listed puzzle's verdict holds a solution reading that was refused or left a light unread."""
    if not isinstance(verdict, dict) or verdict.get("id") not in PUZZLES:
        return False
    sol = verdict.get("solution")
    return isinstance(sol, dict) and bool(sol.get("refused") or sol.get("accepted", 0) < sol.get("lights", 0))


def unfilled(verdict):
    """Whether the verdict's filed puzzle has a light with no answer. An unfiled one does not."""
    import file_archive_org_puzzles as fa
    series, number = verdict["id"].rsplit("-", 1)[0], verdict.get("number")
    if series not in fa._HELD_LISTED:
        fa.held_files(series)  # the planner lists a paper's series before it judges its rows; another caller may not have
    state = fa.filed_state(series, number)
    return state is not None and not state[0]


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(short(v) and unfilled(v) for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, solution=True, due=due)
