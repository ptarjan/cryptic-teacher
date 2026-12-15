"""SELF_CLUED_TAILS (write-time: repair_fetched.self_clue_tails via mechanical(); no scan key moves).
Fault (12-15, replayed on the saved readings under archiveorg-source): a linked answer's tail that is an answer of its own too (its own
clue words, its own printed count filling its own cells, the head's count running through it) was held against the whole answer's count and
the write refused: cryptic-21100's 9-down "(7,2,4,6,7,2,4)" RICHARD OF YORK GAINED BATTLES IN VAIN over 6-down GAINED "(6)", ftcryptic-6802's
12-across "(5,3,9,4)" over 17-down GREENWOOD and 26-down TREE and 19-across "(3,4,3,7,5)" over 21-down MADDING and 24-down CROWD, ftcryptic-7307's
26-across in the groups of 25-down "(5,4)" and 27-down "(4-4)". groups.py models it as `selfClued` on the holder, but no reader set it.
Rule (every paper, no year gate, no threshold): the head's printed count (not the grid's) cuts into its group's lights at word breaks, and a
tail with words that are no pointer (nor a garbled "Sec 2."), a printed count filling its cells, is named in the head's selfClued. Left alone:
a head whose count is one word over lights it does not cut into (independent-1592 "(14)" over 7 + 7, words merged), whose "Across"/"Down"
label contradicts its tails' direction (independent-4026), and a group whose lights before the clued tail begin another phrase the corpus
attests under the same count (ftcryptic-10572's ROBERT LOUIS + GRAVEYARD against ROBERT LOUIS STEVENSON).
Due: the three pages above, read before REREAD (from the verdicts only)."""
from fix_reasons import Reason

TEXT = ("Page refused at the write because a linked answer's tail that has a clue and count of its own (GAINED in RICHARD OF YORK GAINED "
        "BATTLES IN VAIN) was held against the whole answer's count: the tail is now named in selfClued")
REREAD = "2026-12-31T23:59:00+00:00"
PAGES = frozenset({"cryptic-21100", "ftcryptic-6802", "ftcryptic-7307"})


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    if not any(v.get("id") in PAGES for v in row.get("verdicts") or () if isinstance(v, dict)):
        return False
    if fa.deferring_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
