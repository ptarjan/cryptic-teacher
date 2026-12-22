"""LABELLED_COUNT (fa.unlabelled, used by fa.garbled_accept; read-time, no scan, solution or key reads it).
Fault (12-22): the close-up's gate read a count as figures alone, so a reread ending "(two words\u20148, 5)" (the 1930s-50s Telegraph's way
of printing a phrase's count, which fa.CROP_END already read) had no count and was refused unless two readers' lines ended as it
did, and a reader's line kept the label as words the reread lacked. Of the refused replies kept, a handful print it.
Due: the row was read before REREAD and every blank light of an unfiled verdict had its band close-up's reply refused and has a kept
reply that the gate itself now takes, against the lines of the page's kept texts, with such a label in it or in a reader's lines
(fa.label_due). A strip close-up is not queued: its second reader, its own Tesseract read, is not kept."""
from fix_reasons import Reason

TEXT = "Page left blank on a clue its close-up read with the count's words label, taken as the count since"
REREAD = "2026-12-22T16:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    return "inputs" in (row or {}) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
        and fa.label_due(row) and not fa.deferring_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
