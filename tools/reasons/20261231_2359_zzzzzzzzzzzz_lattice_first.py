"""LATTICE_FIRST (fa.alt_rank, _read_best_windows; read-time, no scan, solution or key reads it).
Fault (12-21): a page whose located grid read no lattice was refused "no reading parses" although locate_grid's own page holds the ruled lattice in another box beside
the title. The lattice window is offered on such a page, but it stood behind windows cut from the wrong box, and VLM_WINDOWS ended the loop before it was reached.
Rule (no paper or year named): offered, the lattice window is read first; the best-scoring window is still the one kept.
Due: the page's edition is in tools/data/lattice_first_pages.json (pages refused so whose lattice box reads as a grid now) and the row was read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page refused with its grid located on the wrong box, the ruled lattice beside its title read first since"
REREAD = "2026-12-21T13:30:00+00:00"
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "lattice_first_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
