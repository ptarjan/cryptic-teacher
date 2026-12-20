"""SUNDAY_NARROW_COLUMN: Gale Sunday Times 1931-38 pages whose clue column left of the grid is narrower than SUNDAY_LEFT_SPAN looks for
(its numbers 0.29-0.55 of the grid's width left of it), the DOWN list running on in columns under the grid that no window read.
12-19: 50 pages written or held with lights "no reading laid" (34 of them blank on DOWN lights only), the numbers' edge in each page's cached
probe strip found only by left_numbers(near=True), 1931-02-08 as the type (ACROSS and DOWN to 9 in the column, 10-27 DOWN in three columns
under the grid). No cached words hold the strip under the grid (no rapid/*.under.json for 113 of the 118 blank pages), so the live reread is
the test. Rule: the listed pages (tools/data/sunday_narrow_column_ids.tsv) are read once on the new code, whatever other reason queued them.
Due: a row with a verdict for a listed puzzle that is not complete, read before the stamp. Read once after the stamp."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Sunday Times page whose narrow clue column left of the grid went unfound, its DOWN list under the grid read since"
REREAD = "2026-12-19T23:41:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/sunday_narrow_column_ids.tsv: id, edition)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "sunday_narrow_column_ids.tsv"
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
    return bool(listed) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and any(not v.get("complete") for v in listed)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
