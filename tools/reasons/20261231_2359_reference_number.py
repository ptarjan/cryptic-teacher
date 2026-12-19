"""REFERENCE_NUMBER (fa.reference_numbers in unfit_blanked, bled() taking a number the clue's asPrinted keeps; read-time, no scan, solution or key reads it).
Fault (12-19, the 83 one-bad unfiled pages refused "holds a clue number and text"; unfiled_rounds/rightrefused_NOTES.md): NUMBERED_IN took a number
inside a clue for another clue run in, though it is the clue's own words: a reference to a light opening the clue ("7 24 English trees (7)", times-21654)
or a number inside a sentence ("at No 70 St Mary Axe", "the 19 Club perhaps", "in 80 Days").
Rule (any paper, any year): such a number is kept as the clue's asPrinted when two readers print it where the clue has it (a leading number after the
light's own number; a number inside before the same word), no count stands before it, it is no "Across"/"Down" heading, no lone 0 or 1 (the print's O
and I), no number of the clues either side of this one in its list, and (when the grid has a light of that number) that light has its own clue laid
here whose opening is not the words after the number. A clue that wears another's number, a heading, the page's text or a neighbour's clue stays blank.
Replay on cached words of the 83: 16 pages let through (listed), each checked against its reader lines and, for 11, the picture.
Due: a row whose verdict is a listed puzzle (tools/data/reference_number_ids.tsv) still blank, read before the stamp, no older specific reason due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page left unfiled with one clue refused as holding a clue number, where the number is a reference two readers print inside the clue, read again with the number kept as printed"
REREAD = "2026-12-19T20:43:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/reference_number_ids.tsv: id, what the replay found)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "reference_number_ids.tsv"
        try:
            _IDS = {line.split("\t")[0] for line in path.read_text().splitlines()[1:] if line.strip()}
        except OSError:
            _IDS = set()
    return _IDS


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in ids() and v.get("blank") and not v.get("refused") and not v.get("complete")
               for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
