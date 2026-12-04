"""LINKED_HEAD (read-time; scan keys unchanged): a clue whose printed number names several lights ("18 and 25-No sudden
departure (9,5)", "5&15Do repeat", "6and6 downThis", "12,3,24ac,24dn", "7, 20A, 29", a count "(6,7;6,7)") was filed as its first
number alone, the head's rest left in the clue's words and the count lost, its other lights a "See N" with no count.
Rule (every paper, no year gate): file_trove_puzzles.clues ends a head naming several lights at its last number or direction
word when a dash or the clue's capitalised first word follows with no space, match() lays each later number on the light of
its own direction word, and a count with ";" is read. A held file takes the reread's linked clue (file_archive_org_puzzles.
linked_head_mended, in corrected_clues and keep_held_clues) only when the held lead has no count and no group, the reading's
group holds this light with a count filling its lights exactly, no held answer differs, and the held words are the reading's
(less the head text they open with).
Due: the pages of tools/data/linked_head_pages.json (filed OCR pages whose "See N" light points at a lead filed with no count or
group, or whose lead opens on leftover head text), read before the fix. The selfClued chains are left out."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose clue naming several lights (18 and 25, 5&15, 12,3,24ac,24dn) was filed as its first number alone, no count, its linked lights unlinked, a held file taking the linked clue since"
REREAD = "2026-12-04T23:59:00+00:00"
PAGES = Path(__file__).resolve().parent.parent / "data" / "linked_head_pages.json"


def pages():
    if not hasattr(pages, "set"):
        pages.set = frozenset(json.loads(PAGES.read_text(encoding="utf-8")))
    return pages.set


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    if not any(v.get("id") in pages() for v in row.get("verdicts") or ()):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
