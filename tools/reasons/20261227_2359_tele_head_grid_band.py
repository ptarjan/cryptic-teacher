"""TELE_HEAD_GRID_BAND (fa.tele_early_heading, read-time; no scan key moves; r362 cluster "GaleTelegraph | blanks(4+): no reading
laid a clue on it", 42 rows of 1965-69, 1968-10-18, 1968-10-17, 1968-10-16 ... 1968-05-07).
Cause: the 1968 page sets the cryptic's block at the page's RIGHT (heading "No. 13,338 ACROSS ... DOWN" at x 3161-3747 of 4327), the
Quick's lists at its left (x 150-940). The scan's title box is a clue line mid-list ("its heading over the clue block", crop top
y 3460 against the heading's 3270), 1-2 lists' first clues "no reading laid a clue on it". TELE_HEAD_EARLIER / TELE_LISTS_OVER
(the "above" alternate window) measure the heading with tele_early_heading, whose band is always the page's LEFT 1300 px (SCAN_WIDTH
units) over the SOLUTION heading, so the heading right of it was never seen and no window from it was offered.
Rule (general, any paper/year the loose measured heading read serves): when the default left band finds no heading and the page's
grid stands beyond that band's right edge, the same-size band placed a grid's width left of the grid's left edge is read too; the
heading it finds feeds the unchanged "above" window, tried only after a poor default read and kept only if crop_window.score reads
better, so a page that reads well is untouched.
Due: a Gale Telegraph row of the years the measured heading read serves (to 1989) read before the cutoff, not complete, not refused,
holding 4 or more lights "no reading laid a clue on it", no older specific reason."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose grid and clue lists stand right of the page's left band, the heading over them read from a band placed at the grid since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleTelegraph") or rel.split("UKEnglish/")[-1][:4] > "1989" or "inputs" not in row:
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if not isinstance(blank, dict) or v.get("complete") or v.get("refused") or not v.get("lights"):
            continue
        if sum(1 for why in blank.values() if str(why).startswith("no reading laid a clue on it")) >= 4:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
