"""TAIL_RUN_ON (clue_repair.split_run_on; read-time, no scan or solution key moves).
Fault (40 unfiled pages blank on one to three lights, an across clue numbered 37 or more, "no reading laid a clue on it"; 12-15): the
list's last clue held the next number's words and split_run_on kept them joined, its tail rule reading "n not in have and n <= 36" (a
Telegraph or Times grid past 36 numbers: 37 and 38 across; the lost line is whole in every cached reading, e.g. telegraph-2255 "37 A gas").
Rule (any paper, any year): the tail of a list is split at the next number up to one past the highest number the lists name (and as
before up to 36): the number no clue has, a capitalised word after it, above the clue's own, as split_run_on already did to 36.
Replay on cached words (pure calls, a column rebuilt from the lines round each lost light, so a reconstruction, not the real columns):
21 of the 40 pages have a light the new rule splits off and the old one left (10 whole pages: every blank light split;
tools/data/tail_run_on_ids.tsv). Control, 107,899 filed puzzles (every clue list as filed, each direction's last clue the tail): old and
new split_run_on give the same lists in all of them, 925 of which hold a number-looking run in a clue.
Due: a row whose verdict is a listed puzzle, not complete and not refused, read before the stamp, no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page blank on its last across clues (37 and over), read again with the tail of the list split at the next number"
REREAD = "2026-12-15T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/tail_run_on_ids.tsv: id, host, what the replay found)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "tail_run_on_ids.tsv"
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
    return any(v.get("id") in ids() and not v.get("refused") and not v.get("complete")
               for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
