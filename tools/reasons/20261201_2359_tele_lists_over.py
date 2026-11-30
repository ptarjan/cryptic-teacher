"""TELE_LISTS_OVER (fa._read_window): r335 cluster "GaleTelegraph | blanks(4+): no reading laid a clue on it" 45 -> 91.
Regression check: not one. The 46 new rows were refused ("not a grid", "crashed", "no reading parses") before TELE_HEAD_FIRST /
TELE_CROP_CRASH / LATTICE_HOLD let them read; read, they lay 8-31 clues on 25-36 lights, 5-28 blanks.
Shape (1969-12-31, 13710): the grid taken is the one under a title box lying on a clue line (y 4014-4752); the cryptic's own
heading "No. 13,710 ACROSS" stands at y 3093 and its lists run to y ~3950, 830 px over the grid. The default read took no crop top
(top None) or a window cut LEFT_RISE (80 px) over the grid, so the lists over the grid were never read; TELE_ABOVE_LISTS's
alternate was only offered where sides_columns had cut the window, decided before across_left / heading_sides could.
Rule: for any Gale Telegraph page whose clues stand over its grid, when tele_head_top(loose) stands more than LEFT_RISE over the
grid's top, the window from that heading down to the grid is an alternate whatever window the default read took. Tried only when
the default read is poor (_read_best's weak), kept only if crop_window.score is better: a page that reads well is untouched.
Dry read 1969-12-31: 21 clues / 2 agreed / 30 blank -> 32 clues / 32 agreed / 0 blank.
Due: a Gale Telegraph row read before the cutoff, not complete, holding 5 or more lights "no reading laid a clue on it", no older
specific reason."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose clue lists stand over its grid, the window from the cryptic's heading read as an alternate since"
REREAD = "2026-11-30T20:45:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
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
