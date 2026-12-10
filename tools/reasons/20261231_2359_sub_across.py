"""SUB_ACROSS (columns(): LIST_PREFIX, EDGE_COLUMN, NUMBER_PADDED, SUB_ACROSS; read-time, no scan or solution key moves).
Fault (times-2042, 1936-08-31, 13 clues: 4D "Artist set up by chancy patriarch", 7D "What to do with gests conviction mistletoe at Christ",
17D/18D/21D/23D/25D; times-940, 1933-02-10: 18D "London breakers used foregather in district of Europe, is more without us", 20D): the
Gale Times 1930-39 sets its clue lists in four narrow print columns under the grid, read as two windows of two columns each, and
merge_rows joins every box of a window that stands level. SUB_NUMBERED cut a window at its clue-number clusters, but (a) a window's numbers
that run down past its list into the page's other print (a cricket report's figures under 17, 18, 21, 23) fell twice and refused the cluster,
(b) a window whose first column holds only two numbers (the page's last clues, 18 and 19) had one cluster and was not cut, (c) a recogniser's
box that opens on a number ("20Broadcasts may") starts a line's height left of it, in the column before the cut, and (d) a box across a cut
("1 Not a bearded|16 City of Palestine.") stayed whole in the column its left edge is in. The cached words now give 940 and 2042 whole.
Rule (any paper, no year gate): the cluster is the run of numbers that rises down its column up to the second fall (LIST_PREFIX); a lone
cluster beside a run of EDGE_NUMBERED rising numbers at the window's left edge is two columns (EDGE_COLUMN); a box that opens on a clue number
within a line's height left of a cut belongs right of it (NUMBER_PADDED); the cuts are gutters of split_across and, where the word-level
reading has white across them, of joined_cut (SUB_ACROSS).
Due: a row read before the cutoff whose edition is one of tools/data/count_spliced_editions.json (the 281 "spliced" ones whose filed puzzle
still holds a spelled count with another column's words in it, and the 5 "garbled"), or one of whose verdicts is a puzzle in
tools/data/spliced_pieces_puzzles.json or times-940/times-2042; no specific fix due. It ends when the row is read again.
Rank: count_spliced and spliced_pieces carried no `corrects`, so the queue put them in its last tier (plan places 7k-20k of 51k, days); they
only correct held clues, so they follow the solution reads like sub_pooled and polymath_page (71306b6100f)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose held clues hold a neighbouring print column's words (a box or row across a sub-column cut), read again with the number-cluster cuts of every window"
REREAD = "2026-12-10T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time; old code keeps reading minutes after it: hand-stamp ~25 min past
DATA = Path(__file__).resolve().parent.parent / "data"
NAMED = frozenset({"times-940", "times-2042"})


def counted():
    """The count_spliced editions: {edition: filed puzzle path or None (garbled)}."""
    if not hasattr(counted, "got"):
        got = json.loads((DATA / "count_spliced_editions.json").read_text(encoding="utf-8"))
        counted.got = {**{e: None for e in got["garbled"]}, **got["spliced"]}
    return counted.got


def pieces():
    if not hasattr(pieces, "set"):
        pieces.set = frozenset(json.loads((DATA / "spliced_pieces_puzzles.json").read_text(encoding="utf-8"))) | NAMED
    return pieces.set


def still_spliced(rel):
    """Whether the filed puzzle at `rel` still holds a clue count_spliced refuses (a missing file: nothing to correct)."""
    import file_archive_org_puzzles as fa
    path = fa.ROOT / rel
    if not path.exists():
        return False
    entries = json.loads(path.read_text(encoding="utf-8")).get("entries") or ()
    return any(fa.count_spliced((e.get("clue") or {}).get("text"), (e.get("clue") or {}).get("enumeration")) for e in entries)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    edition = (row or {}).get("edition")
    if not edition or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    if any(v.get("id") in pieces() for v in row.get("verdicts") or () if isinstance(v, dict)):
        return True
    if edition not in counted():
        return False
    rel = counted()[edition]
    return rel is None or still_spliced(rel)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
