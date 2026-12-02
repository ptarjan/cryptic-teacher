"""LISTS_OVER_ANY (fa._read_window, read-time; no scan key moves; r359 cluster "TheDailyTelegraph | blanks(4+): no reading laid a clue on it", 10 rows
1971-06-19, 1971-08-07, 1971-11-06, 1984-12-22, 1984-12-29, 1985-01-05, 1985-01-19, 1985-03-16, 1985-04-06, 1985-04-13).
Cause: TELE_LISTS_OVER's "above" alternate window (the clue lists from the cryptic's ACROSS/DOWN heading over the grid down to it, when
that heading stands more than LEFT_RISE over the grid's top) was offered only to paper.key == "galetelegraph". The archive.org Daily
Telegraph pages have the same layout (title box taken mid-list, 9-16 of 25-47 lights with "no reading laid a clue on it") and were
never offered it; fa.fix_reason gave None for all ten.
Rule (general, any clues-above paper, no paper gate): after a poor default read, when the page's measured heading (tele_head_top, loose)
stands more than LEFT_RISE over the grid, the window from that heading is tried; kept only if crop_window.score reads better, so a page
that reads well is untouched.
Due: a row of a clues-above paper (any but the Gale Telegraph, whose rows TELE_LISTS_OVER already covers) read before the cutoff, not complete, holding 5 or
more lights "no reading laid a clue on it", no older specific reason."""
from fix_reasons import Reason

TEXT = "clues-above page (any paper) whose clue lists stand over its grid, the window from the heading read as an alternate since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or rel.startswith("GaleTelegraph") or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    item = rel.split("/", 1)[0]
    if not any(getattr(paper, "clues_above", False)
               and paper.item.match(item) for paper in fa.FILERS.values()):
        return False  # the window is offered only on clues-above pages: no other paper's row can gain
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if not isinstance(blank, dict) or v.get("complete"):
            continue
        if sum(1 for why in blank.values() if str(why).startswith("no reading laid a clue on it")) >= 5:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
