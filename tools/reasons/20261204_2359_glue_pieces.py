"""GLUE_PIECES (fa.glued_run / inside_replaced via joined_replaced; fa.without_edge_marks in columns(); read-time).
Fault: Gale Times 1930s clues filed with words of the neighbouring print column in them ("Aim at eminence in bun taken in by
them the Church", times-2848 19d; "Flying officer? people", times-2396 7d; "An elk's transfer for the barrister nation",
times-2160 15a; "Insect in a heap on us the roof", times-1756 13a). Evidence, on the cached words of the pages: the reread's
text (archiveorg-source/<id>.json) was clean in all but 1756 13a, the held text kept. Three gaps in the merge that JOINED_HELD
opened: (1) glued_run asked the run the reread lacks to lie inside ONE other clue of the reread: a run two lines made ("bun" of
18a, "taken in by them" of 17d), a run whose owner the reread lost the tail of (2185 19d "been"), and a run in the middle of a
replaced span (transfer [for the barrister] nation / transfermation) all kept the held text; the pool is now the held file's other
clues too, a run is covered by pieces, and a replaced span is searched for a glued sub-run that leaves the reread's words. A run
that only respaces the reread's word ("two words", "twowords") is no run. (2) A read whose recognisers' lines were not joined
(times-2396, 2160: the VLM's two-column crop joined them, the recognisers' boxes kept columns apart) has no joinedRows on its
verdict, so nothing mended: a held file with COLUMN_GLUE_FILE clues or more holding such runs is mended as a joined one. (3) A
short mark left of the first column's numbers ("ns", "5.", "ers" of the page's left column) was dropped only when six stood
there (EDGE_MARKS), else it joined the line it is level with and widened the VLM's crop over that print (1756 13a): dropped
whenever one stands.
Due: a row of the 18 editions of joined_rows_editions.json, or one whose verdict says joinedRows, read before the cutoff."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Times page whose filed clues hold the neighbouring column's words, the clean reread's clues taken over them since"
REREAD = "2026-12-04T23:59:00+00:00"  # placeholder: land_batch stamps the push time, then it is hand-set ~25 min past it
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "joined_rows_editions.json"


def editions():
    if not hasattr(editions, "set"):
        editions.set = frozenset(json.loads(EDITIONS.read_text(encoding="utf-8")))
    return editions.set


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    if row["edition"] not in editions() and not any(isinstance(v, dict) and v.get("joinedRows") for v in row.get("verdicts") or ()):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
