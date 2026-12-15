"""FALSE_LINK (file_trove_puzzles.linked_group + file_archive_org_puzzles.build; any paper, any year; scan keys unmoved).
Fault (30 puzzles whose last verdict is the write gate's "LENGTH A + B: clue says (5) = 5, answer holds 5 alone or 10 linked", 22 unfiled:
independent-4026, -4253, ftcryptic-10512, -10386, -11795, telegraph-16922, -16652, ftcryptic-13054, -13114, independent-6915 ...): the print links a
head to a light and the filing linked it to another, or the linked light was laid a text that is no clue.
Rules: (1) a tail number both directions carry, with no direction word of its own, names the light the print's own "See N" clue points back at the
head from (linked_group's LINK_BACK_POINTER; a direction word still wins; match() lays each later number by its own direction word since 12-04);
(2) a linked light laid a text with no letter in it (a sudoku's digits, "14") is a pointer "See N" with no count, as a blank one is (LINKED_TAIL_DIGITS).
A real linked clue keeps its head, count and group: only the light the tail names changes, and only where the print says which.
Due: a row read before the cutoff whose recorded verdict refused the write on a LENGTH finding of a linked answer ("alone or N linked"); no specific
fix due. It ends when the row is read again."""
from fix_reasons import Reason

TEXT = "page whose write was refused for a linked answer's count (clue says N, answer holds N alone or M linked), read again"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(isinstance(v, dict) and "LENGTH" in str(v.get("refusedWrite") or "") and " linked" in str(v.get("refusedWrite") or "")
               and " alone or " in str(v.get("refusedWrite") or "") for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
