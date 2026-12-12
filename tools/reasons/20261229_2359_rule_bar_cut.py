"""RULE_BAR_CUT (fa.split_across, fa.RULE_BAR; read-time, outside scan(): scan keys and solution_key unchanged).
1930-59 Gale Telegraph pages written incomplete (the shape found; the rule is every paper's): 276 of 695 editions' last rows, 172 with a light blank, 146 of them "no reading laid a clue on it"
(12-11 ledger). On the 1941-43 "ringed" pages (narrow justified columns, 5-10 px gutters) the printed rule is read as a bar inside
the one box that spans two columns, and split_across cut a row only at a clue number near the gutter (BARRED_GLUED also wants the row's
rest to end whole) or a short spill: 1943-06-28 (5513) 18-across, "18 Behind to the last two| at in the embassy (7)" (the far half a
wrapped line with no number, so the clue was laid with the other column's count (7) on a 5-letter light); 1941-04-01 (4819) 13-across,
"source|13\"Steak," (the number's clue wrapped at a comma). 21 of the 146 pages hold such a box in their cached reads; 8 are ringed.
Rule (any paper, any year): a rule's bar with print on both sides, standing at the gutter within its slack by its share of the row's
characters, is the column rule: the row is cut there when no clue number cuts it (the bar dropped).
Due: any paper's row read before the cutoff, no older specific reason, holding a puzzle written with a "no reading laid a clue on it"
blank (verdicts, checked first) whose cached rapid reads then hold a word box with a bar inside (fa.rule_bar_due)."""
from fix_reasons import Reason

TEXT = "page written with a clue lost, two columns' rows read as one box across the rule's bar, the row cut at the bar since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    # the cheap verdict test first: only a row written with a lost-clue blank has its cached words opened
    return fa.rule_bar_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
