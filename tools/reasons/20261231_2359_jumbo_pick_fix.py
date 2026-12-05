"""JUMBO_PICK_FIX (tools/gale_jumbo_read.py PICK_FIX; scan keys and solution_key unchanged).
Fault (timesjumbo-530 591 928, and 862 820 798 1012 871 896 885 949, 506 527 109 378 as far as it reaches): the Times Jumbo page prints the
Times2 Concise's lists as well, on the same grid with the same counts, so the Concise's clues laid on the lights and were filed as the cryptic's.
Rule (any paper's page that prints it): a heading under a printed T2 / times2 / Concise title is the Concise's; a Cryptic title whose headings
are lost has them supplied; the lists under a Concise title are blanked off the cut; where a block still holds several sets its runs are paired
A1 D1 A2 D2 and the pair with the longer clues is the cryptic's.
Due: a ledger row of the 15 pages of tools/data/jumbo_pick_fix.json (530 = IF0502880533, 591 = IF0504233516, 928 = IF0502913352 among them)
not yet read with PICK_FIX (gale_jumbo_read.pick_due)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Times Jumbo page that prints the Times2 Concise's lists too, read again choosing the cryptic's lists by the page's own facts"
REREAD = "2026-12-05T21:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
NAMES = Path(__file__).resolve().parent.parent / "data" / "jumbo_pick_fix.json"


def due(row):
    import file_archive_org_puzzles as fa
    if not row or row.get("file") not in frozenset(json.loads(NAMES.read_text(encoding="utf-8"))):
        return False
    return not row.get("pickFix") and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, blanket=True, kept=True, due=due)
