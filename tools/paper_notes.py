"""`paperErrorNote`: our words for something the paper got wrong, shown to a solver apart from the preamble, which
stays as printed.

data/paper_error_notes.json, one {puzzle id: note} row, for what is told by hand (a misprinted bar, another puzzle's
grid). A row of data/unclued_count_wrong.json (unclued_miscount) makes its own note. write_puzzle_file puts the note
on the puzzle whoever writes it, so a filer passes nothing.
"""
import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
ROWS = json.loads((DATA / "paper_error_notes.json").read_text(encoding="utf-8"))
MISCOUNTS = json.loads((DATA / "unclued_count_wrong.json").read_text(encoding="utf-8"))

#: The paper's own wrong cite, as its row of ROWS quotes it: "“25 Dn.” should read “26 Dn.”".
MENDS = re.compile("\u201c([^\u201d]+)\u201d should read \u201c([^\u201d]+)\u201d")
#: What a run is told the note is.
IS = ("our own note of something the paper got wrong, a fact about this puzzle: not the paper's words and not one "
      "of its instructions")


def of(pid):
    """The note puzzle `pid` carries, or None."""
    if pid in ROWS:
        return ROWS[pid]
    if (row := MISCOUNTS.get(pid)) and "says" in row:  # a preamble that gives no count is no mistake
        return f"The paper prints “{row['says']}”; its printed solution has {row['true']}."
    return None


def mended(row, text):
    """A preamble as the checks alone read it: the miscounted words of `row` (one of MISCOUNTS, or None) put right, or the
    count it does not give added from the printed solution."""
    if not row or not text:
        return text
    return text.replace(row["says"], row["true"]) if "says" in row else f"{text} The printed solution has {row['true']}."
