"""LATE_KIND + CLOSEUP_UNASKED (fa.garbled_lines / fa.late_kind / fa.closeup_unasked; read-time, no scan, solution or key reads it).
Fault (12-21, nearclue_NOTES.md): of the 1,293 failed pages with ONE blank light (every other clue held), 712 never had the blank clue's band asked of the VLM:
the close-up (GARBLED_LINE) took only a flagged word, a lone word, a bracket or an opening lost; a clue a gate refused as a whole ("clue number and text" 113 of
118, "readings differ" 97 of 106, "the same clue as" 51 of 52, glued, the page's text, a count that does not fill the light) was left out of its scope, no test
having measured them unfit. 81 more stood blank only because the read could not ask ("band found, not asked: VLM off").
Rule: such a blank takes the way of BAND_ASK's light: the band the readers' lines give it is read by Tesseract and the VLM; the reply passes garbled_accept's every
test and an OCR reader prints its words exactly (the reply and that reader the two readers). Nothing else changes; a refused reply leaves the blank as it was.
Due: the page's edition is in tools/data/late_closeup_pages.json (the pages whose every blank is of these kinds or was not asked, 1-2 blank lights), or its row
shows a close-up not asked for want of the VLM (fa.closeup_unasked), and the row was read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page left blank on a clue a gate refused as a whole (or an ask the VLM could not take), its band asked of the VLM as the second reading since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "late_closeup_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return "inputs" in (row or {}) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
        and (edition in PAGES or fa.closeup_unasked(row))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
