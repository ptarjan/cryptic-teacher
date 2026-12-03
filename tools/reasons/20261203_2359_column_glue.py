"""COLUMN_GLUE (fa.vlm_carried in _read_best_windows' weak()/tie, fa.glue_dropped in keep_held_clues; read-time, no scan key moves).
Fault (times-2844, Gale Times 1939-04-01, hand-fixed in f01c0b7fc74): the clue block has four columns; the default window read it as
two, so every RapidOCR reader's lines ran straight across two columns ("unparsed" for ch, en5 and times alike) and only the VLM's
reading of each double-width column carried the page, its rows of both columns joined side by side. The filer took the merged
"vlm"+"ch" reading, whose clues took the neighbouring column's continuation lines (1a took 18a's words, 9a/22a swapped "resolute",
14d took 4d's "another chance"), and the page stood complete with every light agreed, so no other window (quarters, halves) was tried.
Rule (general, no paper or year): a read whose scan readers all failed to parse and that only the VLM carried is weak, so the page's
other windows are read, and a window a reader's own list parsed in wins a tie in score over it; a held clue the reread's clean clue
lacks a run of words of (a run another clue of the file has word for word) is replaced by it (glue_dropped; rewritten()'s likeness
gate does not stop it).
Due: a filed Gale Times row (any year) whose verdict's readings name the VLM and whose every scan reader's list is "unparsed", no
older specific reason; cheap, from the ledger row alone."""
from fix_reasons import Reason

TEXT = "Gale Times page read by the VLM alone (every scan reader's list unparsed), the page's other column windows tried and glued clues replaced since"
REREAD = "2026-12-03T06:01:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row or not str(row["edition"]).startswith("GaleTimes") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(v.get("wrote") and v.get("complete") and fa.vlm_carried(v) for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
