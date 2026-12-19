"""HELD_FILEABLE: held pages whose stored copy, joined with the page's last cached reading, already files whole.
Found 12-19: of 3,440 held pages, 308 are whole on reading_whole, and 149 of those also pass every gate of fetch_puzzle.write_puzzle_file
(dry run: integrity, date, near-duplicate). 135 of the 149 were already due, 121 of them under JOIN_UNFILED, where they stand among pages
that may not file and share its one or two slots (88 of its last 130 rereads wrote a whole puzzle, one read at a time); 14 were due by nothing.
Rule: the listed pages (tools/data/held_fileable_ids.tsv) are read once more, claimed ahead of every other reason (this file sorts first) so
that the queue measures them as a class of their own and gives it the slots its yield earns. A list, not a rule over the ledger: judging
one copy costs about a second, the 3,440 held rows about an hour a plan. Left out: refused copies of filed puzzles, integrity refusals,
pages filed under a renamed id.
Due: a row with a verdict for a listed puzzle that is not filed, read before the stamp. A row is read once after the stamp."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "held page whose stored copy and last reading together already file whole, read again to file it"
REREAD = "2026-12-19T12:38:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/held_fileable_ids.tsv: id, the reason that already held it)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "held_fileable_ids.tsv"
        try:
            _IDS = {line.split("\t")[0] for line in path.read_text().splitlines()[1:] if line.strip()}
        except OSError:
            _IDS = set()
    return _IDS


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row:
        return False
    listed = [v for v in row.get("verdicts") or () if isinstance(v, dict) and v.get("id") in ids() and v.get("number") is not None]
    if not listed or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    series = fa.filing_series(fa.paper_of(row.get("edition") or ""))
    return any(fa.filed_state(series, v["number"]) is None for v in listed)


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
