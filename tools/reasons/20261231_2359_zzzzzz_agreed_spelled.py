"""AGREE_SPELLED (fa.agreed_mended_puzzle, mend_garbled_clues.agreed_whole; read-time only, scan keys and solution_key unchanged): a clue the
page's held copy keeps blank, suspect or cut is laid the clue both cached RapidOCR readers print whole, closed by the light's count, and spell
alike letter for letter (spacing, case and marks aside), where the held words are the head of it. The readers' texts differ where `ch` ran words
together ("needsa", "asa") and `en5` spaced them: mend_text refuses a spacing-only edit and wants two readers to carry the same edit, so the
clue was held for ever ("In justice this island needsa change" for "needs a change", 1946-12-04; "It breaks the tape asa possible warm
favourite this win" for "...as a possible warm favourite this winter", 1946-11-15). No year, paper or count is named.
Offline on cached readings (nearmiss_NOTES.md): of 40 one-clue-short first reads 2 become whole, of 100 other held one-short pages 1, and every
clue the rule changes on those pages was read by eye. Blank lights are not laid (both readers share their pixels and a window's stitching: laid
from them alone, 89 of 149 clues of already-whole pages came out wrong).
Due: the 3 editions the rule makes whole (tools/data/agreed_spelled_pages.json), read before the fix."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held one clue short for a word the cached readers print spaced and whole (needsa, asa, a cut tail) read since"
REREAD = "2026-12-20T13:37:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "agreed_spelled_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
