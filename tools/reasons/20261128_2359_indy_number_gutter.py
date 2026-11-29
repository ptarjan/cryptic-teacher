"""INDY_NUMBER_GUTTER (fa.indy_under_numbers, read in fa._read_window): Gale Independent daily 2000-05 pages with a DOWN light blank
"no reading laid a clue on it" whose clue number stood in a number box of its own right of the first gutter (r327, ~60 rows).
Cause (2004-12-21 No 5672, 5 down): three print columns under the grid, their numbers boxes of their own (x 1418, 1787, 2158)
level with the clue text (x 1460, 1831, 2200). over_gutters() cut at thirds of the span: the first gutter at 1822, right of
the second column's numbers (1787-1802) and left of their words. Each number box then joined the first column's row ("19 See
zebra shivering at 5"; the verdict's other blank, 19 across "5 English coasta") and the second column's clue opened without its
number, so no reading laid a clue on that light. under_gutter() / OPEN_NUMBERS found the right gutter (1780) but only for the
two-columns-under-the-grid shape, never for over_gutters()' three.
Fix (read-time; no scan key moves): indy_under_numbers() cuts the first gutter just left of the second column's numbers when
the window left of the second gutter holds exactly two print columns of number starts (a stray group under half the larger's,
from clue text opening on a digit, ignored), the first gutter lies right of the second's numbers, and the first number x, that
cut and the second gutter are evenly pitched (pitch_even). No year gate. The page's other columns are as before.
Due: a Gale Independent daily 2000-05 row read before the cutoff with a verdict not refused, not complete, holding a DOWN light
"no reading laid a clue on it" whose cached clue window shows three evenly pitched print columns of clue numbers."""
from fix_reasons import Reason, registered

TEXT = "Independent page whose second clue column's numbers stood right of the first gutter, the gutter cut at them since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependent") or rel.startswith("GaleIndependentSunday") or "inputs" not in row:
        return False
    name = rel.split("/")[-1]
    if not ("2000" <= name[:4] <= "2005") or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    for stem, other in registered().items():
        if stem < "20261128_2359_indy_number_gutter" and other.due and other.due(row):
            return False  # an older reason rereads it first
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if not isinstance(blank, dict) or v.get("complete") or v.get("refused") or v.get("number") is None:
            continue
        if any(light.endswith("-down") and str(why).startswith("no reading laid a clue on it") for light, why in blank.items()) \
                and fa.indy_three_read(f"{name}_{v['number']}"):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
