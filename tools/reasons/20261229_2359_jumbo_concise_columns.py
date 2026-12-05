"""JUMBO_CONCISE_COLUMNS (tools/gale_jumbo_read.py MASK_FIX; scan keys and solution_key unchanged).
Fault (timesjumbo-105 109 506 518 527 545 591 711 798 820 862 866 871 883 885 896 928 949 378 530 660 683 808 812 822 826 875 877 1012):
the page prints the Times2 Concise's lists beside or under the Jumbo's (same grid; headed "T2 clues" / "times2 clues", or set in a graphic
the OCR loses), the readers laid every list on the lights and the vote kept a column of the Concise's short clues on the cryptic's
lights (798: "Carefully selected (4-6)", "Rotating coupling (6)" on 1 and 21 across). The whole-puzzle average (CONCISE_WORDS 4.5) passed
it; the measured sign is a run of ten same-direction clues averaging under 4.0 words (tools/clue_cutoff.py concise_lights).
Rule (any paper's page that measures it): the Concise's lists are the text columns whose clues average under CONCISE_WORDS words where
another column averages more, and the lists under a printed Concise title; they are blanked off the page and the page read again, kept
only where whole with no such run, else refused. A held file with such a run takes the new reading's clues (held_replaced).
Due: a ledger row of the 31 pages of tools/data/jumbo_concise_columns.json (the 29 found, and 675, 856), or whose clues outnumber its
lights by 1.2, not yet read with MASK_FIX (gale_jumbo_read.mask_due; the Jumbo ledger re-dues by that stamp)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Times Jumbo page whose filed clues hold a column of the Times2 Concise's clues, read again with the Concise's lists blanked off the page"
REREAD = "2026-11-19T23:59:00+00:00"
NAMES = Path(__file__).resolve().parent.parent / "data" / "jumbo_concise_columns.json"


def due(row):
    import file_archive_org_puzzles as fa
    if not row or row.get("file") not in frozenset(json.loads(NAMES.read_text(encoding="utf-8"))):
        return False
    return not row.get("maskFix") and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, blanket=True, kept=True, due=due)
