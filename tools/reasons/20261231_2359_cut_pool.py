"""CUT_POOL (mend_garbled_clues.pooled / cut_clues / cut_mend, fa.cut_closeups / fa.cut_mended; read-time, no scan, solution or key reads it).
Fault: 42 of 1,963 saved clues of a 96-page control (2.1%; Telegraph 1949-50s most) lost words ("Eager to tally for a" for "... for a change",
"Odds on attracting ly kind supporter") or kept the cut half of a word ("Hello's fi", "expected, me"). Measured on the cached words: the
page readers read the line whole in another window of the same print, but mend_garbled_clues.readings keeps ONE window a reader (the one
with most clues in both lists), and CUT_CLOSEUP only asked when exactly one reader's kept window held the whole clue, the filed words some
of its words in order. Of the 22 test clues CUT_CLOSEUP did not reach, 7 now qualify (the others: line lost 5, annotation breaks 6, a word
swapped not lost 4); of the 42 control clues 21 (5 before).
Rule: a light's clue is looked for in EVERY window of each reader (a clue closing on the light's count, or on its length where the file
kept no enumeration); a filed clue that such a reading differs from only by words the filed one lost or a word cut at a window's edge
(prefix or tail fragment), the extra words real, the new words fitting the annotation and the whole mend (mend_text) made, gets one
close-up of its band (BAND_ASK's); the reply stands as the second reading only when it spells that reading letter for letter; decide()
then mends as mend_garbled_clues does. No reading is written without a close-up: two OCR readers of one window read the same cut.
Due: a ledger row with a verdict for a puzzle id of tools/data/cut_pool_ids.json (the filed pages where cached words qualify a clue),
read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Filed page with a clue cut short of the whole clue another cached window of the page reads, a close-up asked as the second reading (CUT_POOL)"
REREAD = "2026-12-15T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
LIST = Path(__file__).resolve().parent.parent / "data" / "cut_pool_ids.json"


def listed():
    return frozenset(json.loads(LIST.read_text(encoding="utf-8"))["ids"])


def due(row):
    import file_archive_org_puzzles as fa
    return bool(row and "inputs" in row and any(v.get("id") in listed() for v in row.get("verdicts") or ())
                and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row))


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
