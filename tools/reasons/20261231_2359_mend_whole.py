"""MEND_WHOLE (fa.mend_held, the write gate; read-time, no scan or solution key moves).
Fault (times-852, 1932-10-29, reread 12-16 05:16): the reread's clues were clean for 10 and 19 and 21 across and 21 down ("Though it is wet
he continues to bat"), and it improves() the held file, so mend_held took none of its corrections and left them to the improving reading.
But the held 13 down was a fault, mend_held returned the file with that one clue mended, and decide() writes a mended file and stops: the
reading was never laid and the neighbours' words stayed ("East African port, siege.").
Rule (any paper, no year gate): mend_held leaves the corrections to the improving reading only when it returns nothing to write.
Due: a row read before the cutoff that mended a held file of a puzzle in spliced_pieces_puzzles.json (the filed puzzles with a neighbouring
column's words in a clue), no specific fix due. It ends when the row is read again."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose reread mended one clue of its file and left its other clean clues out, read again so every clean clue is taken"
REREAD = "2026-12-16T15:26:00+00:00"  # placeholder land_batch.sh stamps with the push time


def sibling():
    """The spliced_pieces reason's module: the owner of the list of puzzles with a neighbouring column's words in a clue."""
    if not hasattr(sibling, "mod"):
        spec = importlib.util.spec_from_file_location("reasons_mend_whole_spliced_pieces", Path(__file__).with_name("20261229_2359_spliced_pieces.py"))
        sibling.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sibling.mod)
    return sibling.mod


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("mended") and v.get("id") in sibling().puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
