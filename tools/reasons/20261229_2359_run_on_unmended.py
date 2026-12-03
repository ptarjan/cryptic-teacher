"""RUN_ON_UNMENDED (fa.run_on_replaced, applied by keep_held_clues and corrected_clues; no scan key moves).
Fault: 421 filed clues in 402 puzzles hold another light's whole clue, an OCR run-on ("It's no rumour he's in charge Five Irish
poems" for a light whose neighbour's clue is "Five Irish poems") that tools/mend_run_on_clues.py will not cut (too little is
left, the copy sits mid-clue, no count or clue number marks the join, a bracket is left open ...). They are listed in
tools/data/run_on_clues_unmended.tsv (puzzle id, light, reason). A reader fix alone never repaired a held file: keep_held_clues
and corrected_clues take a reread clue only through corrects() (one gained word at most) or rewritten()'s likeness gate, so a
clean clue SHORTER than the held run-on one (it lost a neighbour's whole clue) was refused as a rewrite.
Rule (general, no paper or year): a held clue that holds another light's whole held clue (the list's, or any other found by
mend_run_on_clues.hits) is replaced by the reread's clue for that light when the reread's is clean (not suspect, bled, stray, nor a
punctuation fault), its count totals the light's cells, it shares a word of four letters or more with the held clue, and it holds no
other light's whole clue itself. A replaced clue drops its annotation (written against the words that held the other clue).
puzzle_integrity.check_rewrite does not refuse it (only a blank clue or page prose glued in front), and audit_updates.rewrite_side
reads a clue that is a run of the held one's words, three or more shorter, as a fix.
Due: a ledger row of a series the edition queue reads whose verdicts name (verdict "id") a puzzle of the list, read before the cutoff.
The Mephisto, Jumbo and TLS pages are read by side readers (their own ledgers and read_done stamps keyed by page file): not here.
Order: the planner's own (newest edition first across papers)."""
from fix_reasons import Reason

TEXT = "filed clue that ran another light's whole clue on, the held clue replaced by a clean reread of the light since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
#: Series read by their own readers and ledgers (gale_mephisto_read, gale_jumbo_read, gale_tls_read), or not by the queue.
SIDE_READERS = frozenset({"mephisto", "timesjumbo", "tls", "canberra", "listener"})

_IDS = None


def ids():
    """The listed puzzle ids of the series the edition queue reads, read once."""
    global _IDS
    if _IDS is None:
        import file_archive_org_puzzles as fa
        _IDS = frozenset(i for i, _ in fa.run_on_listed() if i.rsplit("-", 1)[0] not in SIDE_READERS)
    return _IDS


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("id") in ids() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, fix_landed=True, newest_landed=True, kept=True, due=due)
