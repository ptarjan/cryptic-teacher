"""`paperErrorNote`: our words for something the paper got wrong, shown to a solver apart from the preamble, which
stays as printed.

data/paper_error_notes.json, one {puzzle id: note} row, for what is told by hand (a misprinted bar, another puzzle's
grid). A row of data/unclued_count_wrong.json (unclued_miscount) makes its own note. write_puzzle_file puts the note
on the puzzle whoever writes it, so a filer passes nothing.
"""
import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
ROWS = json.loads((DATA / "paper_error_notes.json").read_text(encoding="utf-8"))
MISCOUNTS = json.loads((DATA / "unclued_count_wrong.json").read_text(encoding="utf-8"))

#: What a run is told the note is.
IS = ("our own note of something the paper got wrong, a fact about this puzzle: not the paper's words and not one "
      "of its instructions")


def of(pid):
    """The note puzzle `pid` carries, or None."""
    if pid in ROWS:
        return ROWS[pid]
    if row := MISCOUNTS.get(pid):
        return f"The paper prints “{row['says']}”; its printed solution has {row['true']}."
    return None
