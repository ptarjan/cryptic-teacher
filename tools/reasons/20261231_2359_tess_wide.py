"""TESS_WIDE (ocr_clues.read_scale, TESS_MAX_SIDE; a pin _TESS_WIDE_FIX in file_archive_org_puzzles).
Cause: full_pass.log "crashed: RuntimeError: tesseract failed (1): Image too large: (34088, 896)". ocr_clues.read_words read every image at UPSCALE (2),
so a Tesseract reader's strip over 16,383 px became more than the 32,767 px Tesseract takes, and the whole title's read crashed (6 pages in
the last 80 MB of the log, Gale Telegraph 1960s and Times-style pages).
Rule: a Tesseract read is upscaled by the largest factor that keeps its longer side within TESS_MAX_SIDE (at most UPSCALE); every read that
fitted is unchanged, so the scan keys stand (pinned) and nothing is scanned again.
Due: a ledger row with a verdict refused "crashed: ... Image too large", read before the cutoff."""
from fix_reasons import Reason

TEXT = "page whose Tesseract read crashed 'Image too large' (an upscaled strip past 32,767 px), its strip read at a smaller upscale since"
REREAD = "2026-12-31T23:59:00+00:00"  # the placeholder land_batch.sh stamps with the push time


def due(row):
    import file_archive_org_puzzles as fa
    if fa.specific_fix_reason(row):
        return False
    return any("Image too large" in str(v.get("refused") or "") for v in (row or {}).get("verdicts") or ()) \
        and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
