"""IOS_FRAME (ios_barred.frame_box, read-time; r338 Gale Independent on Sunday clusters "pending: no grid: the search found no grid"
33 rows, mostly 1990-94, and "refused: no reading parses" 28 rows).
Tally of the 61 open rows by what the cached grid crop shows (rules fitted on the page, not read by eye): 44 rows hold a Beelzebub
12 x 12 barred grid whose located box is not square (e.g. 720 x 660 px: the title's foot cutting the top row of a grid that
stands beside the title, a footed() trim at the last row, a faint rule edge), so listener_grid counted 11 x 12 / 12 x 11 and
"the white cells span 11 rows and 12 columns" was no grid; 11 rows (2005-10) are a blocked 15 x 15 grid refused for its clue
lists (not this reason), the rest 12 x 12 grids that read and failed on the lists.
General rule: the Beelzebub grid is a square of 12 cells on a lattice of thin rules a pitch apart. After a poor default read of
a Gale Independent on Sunday page whose located box is not the lattice's square (>= 10 of the 13 lines on a rule on one axis,
the box's own span on the other), the page is read again from the lattice's square (window "iosframe"), its cells read evenly
over that frame, accepted by read_found's own second reader (no blocks, bars 180-degree symmetric, 28-40 lights); kept only if
_read_best scores it better, so a filed page cannot read worse.
Offline (grid level, crops cut from the squared box): 28 of 44 rows read a symmetric 12 x 12 grid with 32-38 lights where the
default read had none; the 16 left have faint rules (read_frame then reads evenly over the square, 7 more symmetric 1.00).
Outside ocr_clues.py and clue_text.py: scan keys unchanged (r180 keys2.py to run against HEAD~1).
Due: a Gale Independent on Sunday row read before the cutoff, not filed whole, whose last verdict is an unread grid ("the white
cells span ..", "no 12x12 lattice", "bars are .. symmetric") or refused "no reading parses", that no older specific reason
makes due."""
from fix_reasons import Reason

TEXT = "Independent on Sunday Beelzebub page whose grid box was a row or column short, read again from the lattice's 12 x 12 square since"
REREAD = "2026-12-01T04:25:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependentSunday") or "inputs" not in row or not row.get("verdicts"):
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row["verdicts"]:
        why = str(v.get("imageUnread") or "")
        if v.get("complete") or (not v.get("pending") and not v.get("refused")):
            continue
        if why.startswith(("the white cells span", "no 12x12 lattice", "the bars are", "too few neighbouring", "the barred reading")):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
