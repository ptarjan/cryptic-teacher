"""The Gale Telegraph pages refused "quick-set" because the Quick's ACROSS took the title, three causes. The "numbered" window,
which looks for the cryptic's heading over it, took no ACROSS/DOWN pair where no Quick caption was read (fa.tele_pair_heads), and
cut every clue number off the ACROSS column where the gutter beside it holds a rule the ink walk stops short of (fa.list_left).
And where the readers' pass had that window's cryptic, the pass after it dropped it for the layout's own Quick set
(QUICK_DROPPED, fa.verdict_refused_blank).
Due: a Gale Telegraph or Sunday Telegraph row read before the stamp whose verdict was refused "quick-set"."""
from fix_reasons import Reason

TEXT = "a Gale Telegraph page read with the Quick's clue list, the cryptic's own heading and lists found and kept since"
REREAD = "2026-12-24T10:01:00+00:00"


def due(row):
    """A Gale Telegraph or Sunday Telegraph row read before REREAD with a verdict refused "quick-set"."""
    rel = row.get("edition") or ""
    if not rel.startswith(("GaleTelegraph", "GaleSundayTelegraph")) or "inputs" not in row:
        return False
    import file_archive_org_puzzles as fa
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("cause") == "quick-set" for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
