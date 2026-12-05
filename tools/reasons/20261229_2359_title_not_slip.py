"""TITLE_NOT_SLIP (fa.placed, digit_slip; read-time, outside scan(): no scan or solution key moves): a page whose own title
and solution heading agree (No n over the solution of n - 1) was filed as the date's count when that count was no digit's slip of n.
Fault (times-1649, times-1162 held another puzzle's answers): 1935-05-27's Gale page prints No. 1,638 over the solution of
1,637 (twelve issues back, the page is another day's) and was filed as 1,649, the count of the filed neighbours: its clues
("I rob Ian in Africa", NAIROBI) beside the solution of the real 1,649 on 05-28's page (INSTANT, PASTIME, ICHDIEN). 1162's
solution came off a 1967 Telegraph heading (SOLUTION_FAR_LAG's, already due).
Rule (every paper, no year or edition gate): a vouched title no filed puzzle holds, two or more digits off the count at the same
length, stands (the date-order checks then refuse it: the page is no issue of the day) instead of being overruled by the count.
A one-digit slip (11999 over 11998 for 11909), a lost or gained digit, a title filed for another day, one off the count: as before.
Of 11 same-length vouched renumberings in the ledgers 3 change (times-1649, ftcryptic-5075, ftcryptic-3703); in each the count's
number is the title of another page or the heading of the next issue's.
Due: a verdict renumbered off its title (read_as), same length, two or more digits off, the page's solution heading read_as - 1.
A refusal leaves the held file; those files are to be cleared by hand (times-1649 holds No. 1,638's clues)."""
from fix_reasons import Reason

TEXT = "page filed as the date's count though its title and solution heading agree on a number two digits off it, now refused as no issue of that day"
REREAD = "2026-12-05T06:35:00+00:00"


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    heads = {s.get("number") for s in (row.get("scan") or {}).get("solutions", ())}
    for v in row.get("verdicts") or ():
        n, ra = v.get("number"), v.get("read_as")
        if isinstance(n, int) and isinstance(ra, int) and n != ra and not fa.digit_slip(ra, n) and ra - 1 in heads:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
