"""HELD_FILEABLE: held pages whose stored copy, joined with the page's last cached reading, already files whole.
Found 12-19: of 3,440 held pages, 308 are whole on reading_whole, and 149 of those also pass every gate of fetch_puzzle.write_puzzle_file
(dry run: integrity, date, near-duplicate). 135 of the 149 were already due, 121 of them under JOIN_UNFILED, where they stand among pages
that may not file and share its one or two slots (88 of its last 130 rereads wrote a whole puzzle, one read at a time); 14 were due by nothing.
Rule: the listed pages (tools/data/held_fileable_ids.tsv) are read once more, claimed ahead of every other reason (this file sorts first) so
that the queue measures them as a class of their own and gives it the slots its yield earns. A list, not a rule over the ledger: judging
one copy costs about a second, the 3,440 held rows about an hour a plan. Left out: refused copies of filed puzzles, integrity refusals,
pages filed under a renamed id.
Due: a row with a verdict for a listed puzzle that is not filed, read before the stamp. A row is read once after the stamp.
MORE (12-19, later): the list is refreshed with the held pages that file whole on that day's code and were not listed ("whole": 13bbcc1cad5
held() keeps the pick over a stray letter, 53bbaf83574 REFERENCE_NUMBER) and the pages UNION_READS (fa.union_reads) makes whole ("union": a
light the reading leaves bad takes the stored copy's clue where a cached reader prints the same words; join_copy, so the reread files it).
A row of those two kinds has its own stamp (MORE_REREAD), so the pages already read once since REREAD are not asked twice."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "held page whose stored copy and last reading together already file whole, read again to file it"
REREAD = "2026-12-19T12:38:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MORE_REREAD = "2026-12-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MORE_KINDS = ("union", "whole")  # the second column of tools/data/held_fileable_ids.tsv for the rows MORE added
_IDS = None


def ids():
    """{listed puzzle id: the reason that already held it, or "union"/"whole" (MORE)} (tools/data/held_fileable_ids.tsv: id, that reason)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "held_fileable_ids.tsv"
        try:
            _IDS = {f[0]: f[1] if len(f) > 1 else "" for f in (line.split("\t") for line in path.read_text().splitlines()[1:] if line.strip())}
        except OSError:
            _IDS = {}
    return _IDS


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row:
        return False
    listed = [v for v in row.get("verdicts") or () if isinstance(v, dict) and v.get("id") in ids() and v.get("number") is not None]
    if not listed:
        return False
    series = fa.filing_series(fa.paper_of(row.get("edition") or ""))
    for v in listed:
        stamp = MORE_REREAD if ids()[v["id"]] in MORE_KINDS else REREAD
        if fa.scan_queue.read_before(row, fa.scan_queue.when(stamp)) and fa.filed_state(series, v["number"]) is None:
            return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
