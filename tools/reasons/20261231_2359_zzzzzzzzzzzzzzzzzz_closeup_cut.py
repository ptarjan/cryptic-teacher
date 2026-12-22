"""CUT_COUNTLESS (fa.garbled_own) and LONE_JOINED (ocr_clues.lone_joined, used by fa.garbled_accept); read-time, no scan, solution or
key reads them.
Fault (12-22): a close-up reply carrying the neighbour's tail over a clue that printed no count was never cut to the clue, and a count
line ("(7)") was taken for the line opening on light 7, so both were refused as "reply does not open on the number"; and a
letter-spaced word of three letters, or one spaced only in part ("h u m", "M e d iterranean"), stayed as lone letters and was refused.
Due: the row was read before REREAD and every blank light of an unfiled verdict had its band close-up's reply refused and has a kept
reply one of the two rules reads anew and the gate itself now takes, against the lines of the page's kept texts (fa.label_due); or, for a page that kept no texts, each such blank's kept reply holds a letter-spaced word the gate takes on the
reply's own tests (fa.spaced_due)."""
from fix_reasons import Reason

TEXT = "Page left blank on a clue its close-up read under a neighbour's tail or letter-spaced, taken since"
REREAD = "2026-12-31T23:59:00+00:00"  # land_batch stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    return "inputs" in (row or {}) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
        and (fa.label_due(row, fa.cut_or_spaced) or fa.spaced_due(row)) and not fa.deferring_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
