"""COLUMN_GLUE (fa.glue_suspect (vlm_carried, or a loosely laid list with a count off its light) in _read_best_windows' weak()/tie, fa.glue_dropped in keep_held_clues; read-time, no scan key moves).
Fault (times-2844, Gale Times 1939-04-01, hand-fixed in f01c0b7fc74): the clue block has four columns; the default window read it as
two, so every RapidOCR reader's lines ran straight across two columns ("unparsed" for ch, en5 and times alike) and only the VLM's
reading of each double-width column carried the page, its rows of both columns joined side by side. The filer took the merged
"vlm"+"ch" reading, whose clues took the neighbouring column's continuation lines (1a took 18a's words, 9a/22a swapped "resolute",
14d took 4d's "another chance"), and the page stood complete with every light agreed, so no other window (quarters, halves) was tried.
Rule (general, no paper or year): a read whose scan readers all failed to parse and that only the VLM carried is weak, so the page's
other windows are read, and a window a reader's own list parsed in wins a tie in score over it; a held clue the reread's clean clue
lacks a run of words of (a run another clue of the file has word for word) is replaced by it (glue_dropped; rewritten()'s likeness
gate does not stop it).
Second shape (times-2848, 1939-04-06): the readers' lists did parse, across columns (a gutter crop of four columns read as two:
1a "Favourite value in" took 18a's count "(10)" for a light of 8 and 18a ended "(Sussex)", 2d took 7d's "shillings"), so no strict
list fitted the grid (imageDisagrees: "the enumeration reads as ['10'], the grid holds 8 letters") and the page was laid clue by
clue (looseLaid). The VLM pass ignores imageDisagrees alone (crop_window.poor image_ok), so the page stood: a read with a loosely
laid list and a clue count off its light is glue_suspect too (weak, and loses a tie to a window whose list fitted).
Due: a filed Gale Times row (any year), no older specific reason, whose last row has a written, complete verdict that is glue_suspect
(VLM alone with every reader's list unparsed, or loosely laid with a count off its light), or whose edition is in
tools/data/column_glue_carried.json. An answers-only reread keeps none of the read's readers (verdict readings ["held"]) and is the
edition's last row, and due() sees only the last row (times-2185, -2736). The list (sorted edition rels) was made by a replay of
each Gale Times edition's ledger rows in order (filed-gale.jsonl, 12-03): an edition is named when its last row holds an answers-only
verdict of an id that an earlier row wrote from a glue_suspect read (a later full verdict of the id clears it): 593 VLM-alone writes
and 1,185 loosely laid ones (count off a light, or a reading the VLM is part of), 1,778 editions in all. The loose ones were first
left out as unproven; #cryptic-crosswords' review then withdrew times-2848 (count off a light) and times-1752 (1935-09-24, "en5"+"vlm"
laid loosely) for glued clues, so both loose shapes are named. Read-time glue_suspect stops new such writes. The list loads once."""
from fix_reasons import Reason, registered

TEXT = "Gale Times page read with no reader's list fitting its grid (the VLM alone, or lists glued across columns), the page's other column windows tried and glued clues replaced since"
_CARRIED = []


def _carried():
    """The editions of tools/data/column_glue_carried.json, loaded once."""
    if not _CARRIED:
        import json
        from pathlib import Path
        path = Path(__file__).resolve().parent.parent / "data" / "column_glue_carried.json"
        _CARRIED.append(frozenset(json.loads(path.read_text(encoding="utf-8"))))
    return _CARRIED[0]


REREAD = "2026-12-03T08:07:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row or not str(row["edition"]).startswith("GaleTimes") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if registered()["20261229_2359_glued_clues"].due(row):
        return False  # a page known to hold glued clues: that newer reason reads it first
    if fa.deferring_reason(row):
        return False  # an older, specific reason the plan keeps (not an answers-only one: fa.deferring_reason) makes the row due: it keeps the row and its rank
    return row["edition"] in _carried() or any(v.get("wrote") and v.get("complete") and fa.glue_suspect(v)
                                               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
