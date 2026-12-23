"""SUSPECT_RELAY (fa.suspect_relaid / suspect_relay_ok / relay_band, from _cut_judged; read-time, cached words only; no scan, solution
or key reads it). Fault (12-22, Gale Telegraph held "incomplete: 0 blank" over a suspect word): the page's cached lines mostly print the
clue whole, but the reading held a garbled copy of a line beside the good one ("about to make s mstase make a mistake"), a word broken
at a line's end ("cer- tainly") or a misread the other window has right ("palindromlc"). Only a clue held cut was laid again.
Rule (no paper or year named): a clue holding a suspect word is laid from both readers' settled lines, the count the light's, where
every word it drops is OCR's own.
Due: the page's edition is in tools/data/suspect_relay_pages.json (a cached-words replay completes it) and the row was read before
REREAD. Rank 2 and a file name before the 20261230 and 20261231 reasons, as relay_aligned."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held for a word no print has that the readers' lines print right, read again with the clue laid from those lines"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "suspect_relay_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
