"""GLUE_RUNS (fa.glued_run's token_run branch, fa.fragment_ends via glue_mended; read-time merge only).
Fault left after GLUE_PIECES, on the cached words of times-2160 and 2185: the reread's text (archiveorg-source/<id>.json) was clean
and the held text kept. (1) A neighbour's words standing whole where the reread has words of its own ("how charged better than the
-- (with)" for "how charged with punishments the -- (Henley)": "better than the" is 27 across's) were no run: glued_run only
looked at spans the reread had fewer words for; such a run of two words or more now counts as the file's own evidence (a file
with one is mended). (2) A last word garbled to a fragment ("Chinaman's rc" for reward, "no ous" for doubt) passed as held-clean
(rc and ous are in the corpus or lexicon): fragment_ends takes the reread's longer last word when the rest of the clue is the same.
Due: the same editions as GLUE_PIECES, read before the cutoff (land_batch stamps the push time)."""
import json
from pathlib import Path

from fix_reasons import Reason

EDITIONS = Path(__file__).resolve().parent.parent / "data" / "joined_rows_editions.json"
TEXT = "Gale Times page whose filed clues hold the neighbouring column's words or a cut last word, the clean reread's clues taken over them since"
REREAD = "2026-12-04T23:59:01+00:00"  # placeholder: land_batch stamps the push time, then it is hand-set ~25 min past it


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
