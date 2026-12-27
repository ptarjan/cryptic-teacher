"""BLANK_EYE (fa.eye_relaid, in blank_relaid; read-time, no scan, solution or key reads it).
Fault (12-26): pages read and joined to a grid were held unfiled over one to three blank clues whose lines both OCR readers had cached, glued to
the next column or with the count misread: the words were there and their segmentation was not.
Rule (no paper or year named): a blank light is asked of the VLM in the column the page's lines place it in, and laid where one reader's cached
lines print the same letters, line under line, after the light's number, its count filling the light.
Due: the page's edition is in tools/data/blank_eye_pages.json (found whole on a run of the asks) and the row was read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held unfiled over blank clues its cached lines print, read by the VLM and matched to them since"
REREAD = "2026-12-27T07:30:00+00:00"
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "blank_eye_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
