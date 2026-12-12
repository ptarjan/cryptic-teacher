"""TELE_QUICK_ROW (fa.on_quick_row_or_under, under_quick's one test of "on the Quick caption's row or under it"; 1999-2000 Gale
Telegraph weekdays still refused as the Quick set after tele_numbered_first, 12-11 18:50 ABT: 23026 first).
Cause: under_quick compared the ACROSS word's top with the caption's top plus a fixed 10 px slack. 23026's Quick ACROSS stands
[777,4622,883,4667], its "Quick crossword" caption [177,4633,485,4678] (both readers): the ACROSS 11 px over the caption's top,
the two on one row. So tele_title_under_quick said no (no "No. N ACROSS" row, under six clue counts), the numbered window was never
registered (no numhead band cached, windowsRefused {"titlequarters": "quick-set"} only), and the Quick-title windows read the
Quick's list, refused as the Quick set. Its sibling 23050 (ACROSS 2 px over its caption) filed through the numbered window.
Rule (any Gale paper, any year): a heading box is on the Quick caption's row or under it when its foot reaches the caption's top
(rows overlap), within the caption's foot + QUICK_ACROSS_DROP and QUICK_ACROSS_DROP left of it for the Quick's own ACROSS (under_quick),
any distance for "not over every caption" (the checks of tele_pair_heads, tele_numbered_heads, the ACROSS anchors): one helper,
on_quick_row_or_under, owns it. Read-time: no scan key moves.
Due: a Gale Telegraph row read before the cutoff whose verdict was refused as the Quick set and tried no "numbered" window (its
windowsRefused holds none, its titleBox is not the numbered heading); decided from the verdicts alone; no older specific reason."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose Quick set was refused as the cryptic's, the numbered heading window tried when its Quick ACROSS shares the caption's row since"
REREAD = "2026-12-12T01:01:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or not str(row.get("edition") or "").startswith("GaleTelegraph") or fa.specific_fix_reason(row):
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("cause") == "quick-set" and not v.get("wrote") and "numbered" not in (v.get("windowsRefused") or {})
               and "numbered" not in str(v.get("titleBox") or "") for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
