"""JUMBO_ORIGIN_FIX (tools/gale_jumbo_read.py ORIGIN_FIX; scan keys and solution_key unchanged).
Fault (timesjumbo-798 26d 33d 35d 46d, 822 34d 43d 48d, 875 19d 26d, 812 33d): the page's Concise set (Times2) stands beside the cryptic's, and a
Concise ACROSS line whose number is a cryptic DOWN light's number was laid on that light by number and length alone, and written over the held clue
on a "corrected" write (798 35d's printed (6,5) ran past its light, so its count was dropped and its text kept).
Rule (any page): a clue is laid only if its printed line stands in a list of the cryptic's own set under the light's direction (list membership by run:
consecutive ascending numbers in one column); a clue alike a line of another list and of none of the cryptic's is blank; a clue with no member line
never replaces a held clue; the ledger row's "origin" says each clue's stage, direction, run and column.
Due: a ledger row with a "corrected" write not yet read with ORIGIN_FIX (gale_jumbo_read.origin_due), by that property, no page list."""
from fix_reasons import Reason

TEXT = "Times Jumbo page whose held clues were replaced by a reread, read again asking each clue's line its list (the cryptic's, under the light's direction)"
REREAD = "2026-12-06T02:45:00+00:00"  # the placeholder land_batch.sh stamps with the push time


def due(row):
    import file_archive_org_puzzles as fa
    import gale_jumbo_read as gj
    return gj.origin_due(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, blanket=True, kept=True, due=due)
