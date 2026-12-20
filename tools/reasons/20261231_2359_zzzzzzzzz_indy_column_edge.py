"""INDY_COLUMN_EDGE (fa.indy_span_end in indy_under, UNGLUE_CUT's lost_cut in _read_window_routed; read-time, cached words only, no scan, solution or key reads it).
Fault (12-20, 431 of the 7,480 filed Gale Independents hold a clue that starts with a lowercase letter): the clue's first printed line is missing. Two causes found
on cached words: A, a recogniser's box runs the next column's clue number on to the end of the line above ("Call immediately preced- 25"; independent-3850 1 across
filed "ing appointment"), which the second read now cuts (lost_cut); B, the DOWN column beside the grid had its window's right edge at its number's x plus one pitch less
20, inside the column's own print, so every first line longer than that was dropped (independent-4030 3 down filed "glasses", "Type that is seen wearing" lost), which now
reaches the end of the column's measured span.
Trigger (CUT_SHOWN, _read_best): the first read is as ever; a second read follows when a light is blank or the page itself shows a cut (lost_cut would change the window's
lines, or a column's lines run past the edge indy_under gave it), the cuts and the wider edge belonging to the second read alone. It stands only if it scores better; else the
first read stands and each clue the second read lays fuller (fuller_merge) is laid in it. Listed pages are those where the cached words show the trigger (pre-filter).
Replay on cached words (cutstart_NOTES.md): the numbers are in the commit message.
Due: a row whose verdict is a listed page (tools/data/indy_cut_first_ids.tsv: id, cause, what the cached words show; the pages whose cached readers both print the line
the filed clue lacks, selected by the pre-filter cutstart/prefilter.py), written, not refused, read before the stamp, no older specific reason due. A held clue the reread
lays fuller is taken by keep_held_clues' FULLER_READING."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Independent page whose clue lost its first printed line (a number run on to the line above it, or a column window cut short of its lines), read again with the line laid"
REREAD = "2026-12-20T18:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/indy_cut_first_ids.tsv: id, cause, evidence)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "indy_cut_first_ids.tsv"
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
    return any(v.get("id") in ids() and v.get("wrote") and not v.get("refused")
               for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
