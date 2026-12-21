"""SUNDAY_UNDER_LATTICE: Gale Sunday Times 1930s pages whose DOWN list stands under the grid in columns of two or three clues (the 1931
pages print three columns), so under_edges never found SUNDAY_UNDER_LINES (4) numbers at one edge and no window laid the under-grid
columns: "no line" for those numbers. 12-20: the window after the layout's ("underlattice", the numbers of all the columns on the first
column's pitch, glued numbers cut, _read_best keeping it only if it scores better) read on the cached readings of 11 pages: 1931-02-01 22 ->
27 of 30 clues (8 -> 3 blank), 1937-03-28 19 -> 20 of 24, 1935-09-15 18 -> 18 of 24 with three DOWN lights laid; the other 8 unchanged.
Control of 24 pages, 18 whole: none laid fewer clues; 1930-04-27 14 -> 20 of 32 (23-across lost), 1937-05-09 19 -> 26 of 26 (filed whole already).
Rule: the listed pages (tools/data/sunday_under_lattice_ids.tsv) are read once on the new code, whatever other reason queued them.
Due: a row with a verdict for a listed puzzle that is not complete, read before the stamp. Read once after the stamp."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Sunday Times page whose DOWN list stands in short columns under the grid, read since with the lattice of their numbers"
REREAD = "2026-12-20T23:41:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/sunday_under_lattice_ids.tsv: id, edition)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "sunday_under_lattice_ids.tsv"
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
